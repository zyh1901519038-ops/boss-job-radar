import asyncio
import os
import random
import re
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlencode, urlsplit

from . import boss_api
from .config import CITY_CODES, NATIONWIDE_CITY_CODE, Settings, resolve_job_url
from .models import RawJob
from .stealth import (
    before_read,
    clear_cooldown,
    cooldown_remaining,
    describe_environment,
    dwell,
    launch_persistent,
    mark_cooldown,
    playwright_factory,
    security_hit,
    warmup,
    warmup_enabled,
)

if TYPE_CHECKING:
    from playwright.async_api import Locator, Page

SEARCH_URL = "https://www.zhipin.com/web/geek/jobs"
# 2026 版列表用 .job-card-box；保留旧版 .job-card-wrapper 兼容。
CARDS = ".job-card-box, .job-card-wrapper"
CARD_TITLE = ("a.job-name", ".job-name")
CARD_COMPANY = (".boss-name", ".company-name")
CARD_SALARY = (".job-salary", ".salary")
CARD_AREA = (".job-area", ".company-location")
# BOSS 用图标字体把薪资数字换成私有区字符（U+E031 起连续 10 个即 0-9）。
SALARY_DIGIT_BASE = int(os.getenv("BOSS_SALARY_DIGIT_BASE", "0xE031"), 0)
_VALID_SALARY_RE = re.compile(
    r"^(?P<low>\d+(?:\.\d+)?)(?:[KkWw万])?(?:[-~—–至](?P<high>\d+(?:\.\d+)?))?"
    r"(?:(?:[KkWw万]|元)(?:/[天日月时年])?|/[天日月时年])"
    r"(?:[·・x×*]?\d{1,2}薪)?$"
)
DEFAULT_BROWSER_TARGET = 30
MAX_SCROLL_ROUNDS = 4
SCROLL_WAIT_SECONDS = 0.8
LOGIN_PATH_HINTS = ("/web/geek/guide", "/web/user/", "/login", "/web/passport/")
SECURITY_PATH_HINTS = ("/security", "/captcha", "/verify")
VERIFY_SELECTORS = (
    "#nc_1_wrapper",
    ".nc-container",
    ".geetest_panel",
    ".captcha-wrapper",
    'iframe[src*="captcha"]',
    # 只认带二维码的登录弹窗；BOSS 的 .login-dialog 容器常驻 DOM，单独判定会误伤。
    ".login-dialog .qrcode",
    ".login-register-content .qrcode",
)
LOGIN_MESSAGE = "需要登录：请在浏览器窗口扫码登录 BOSS 账号（若停在简历引导页则补一下简历），登录态会保留在本地 profile。"
SECURITY_MESSAGE = "命中安全验证：请在浏览器窗口完成滑块/验证码，或更换出口 IP 后重试。"


class VerificationRequired(Exception):
    pass


class CollectionError(Exception):
    pass


async def detect_verification(page: "Page") -> str | None:
    """区分「安全验证」「登录墙」「验证码控件」三类拦路，给出可执行提示。"""
    parsed = urlsplit(page.url)
    path = parsed.path.lower()
    query = parsed.query.lower()
    if any(hint in path for hint in SECURITY_PATH_HINTS) or "_security_check=" in query:
        return SECURITY_MESSAGE
    if any(hint in path for hint in LOGIN_PATH_HINTS):
        return LOGIN_MESSAGE
    for selector in VERIFY_SELECTORS:
        if await page.locator(selector).first.is_visible():
            return SECURITY_MESSAGE
    for message in (
        "请完成安全验证",
        "请完成滑块验证",
        "请先登录后查看",
        "微信扫码",
        "扫码登录",
    ):
        if await page.get_by_text(message, exact=False).first.is_visible():
            return LOGIN_MESSAGE if "登录" in message or "扫码" in message else SECURITY_MESSAGE
    return None


async def cards_ready(page: "Page") -> bool:
    """列表或空结果已渲染即视为页面可用，优先级高于任何登录/验证信号。"""
    try:
        if await page.locator(CARDS).first.is_visible():
            return True
    except Exception:  # noqa: BLE001 - 探测失败按未就绪处理
        return False
    try:
        return await page.get_by_text("暂无相关职位", exact=False).first.is_visible()
    except Exception:  # noqa: BLE001
        return False


async def wait_for_results(
    page: "Page",
    on_waiting: Callable[[str], None],
    on_resumed: Callable[[], None],
    *,
    verification_seconds: float = 120,
    loading_seconds: float = 15,
    interval: float = 1,
) -> None:
    loop = asyncio.get_running_loop()
    loading_deadline = loop.time() + loading_seconds
    verification_deadline = None
    while True:
        # 先判成功：登录浮层可能常驻 DOM，但列表已经出来就说明能采。
        if await cards_ready(page):
            if verification_deadline is not None:
                on_resumed()
            return
        message = await detect_verification(page)
        now = loop.time()
        if message and verification_deadline is None:
            verification_deadline = now + verification_seconds
            on_waiting(message)
        if verification_deadline is not None and now >= verification_deadline:
            raise VerificationRequired("人工验证等待超时，已保留历史岗位。")
        if verification_deadline is None and now >= loading_deadline:
            raise CollectionError("职位列表未能加载，请检查网络或网页显示。")
        deadline = verification_deadline if verification_deadline is not None else loading_deadline
        await asyncio.sleep(min(interval, max(0, deadline - now)))


async def _text(card: "Locator", selector: str) -> str:
    element = card.locator(selector).first
    return (await element.inner_text(timeout=2000)).strip() if await element.count() else ""


async def _first_text(card: "Locator", selectors: tuple[str, ...]) -> str:
    for selector in selectors:
        value = await _text(card, selector)
        if value:
            return value
    return ""


def decode_salary(text: str) -> str:
    """还原被图标字体替换的薪资数字，并校验薪酬语法，异常乱码置空避免入库。"""
    digits = {SALARY_DIGIT_BASE + index: str(index) for index in range(10)}
    out: list[str] = []
    for char in text:
        code = ord(char)
        if code in digits:
            out.append(digits[code])
            continue
        if 0xE000 <= code <= 0xF8FF:  # 其它私有区字符一律视为噪音
            continue
        out.append(char)
    decoded = "".join(out).strip()
    if not decoded:
        return ""
    compact = re.sub(r"\s+", "", decoded)
    if re.fullmatch(r"(?:薪资)?面议", compact):
        return decoded
    match = _VALID_SALARY_RE.fullmatch(compact)
    if not match:
        return ""
    if match.group("high") and float(match.group("low")) > float(match.group("high")):
        return ""
    return decoded


def build_search_params(settings: Settings) -> dict[str, str]:
    city = settings.city.strip()
    keyword = settings.keyword.strip()
    if city and city not in CITY_CODES:
        if city not in keyword:
            keyword = f"{city} {keyword}".strip()
        return {"city": NATIONWIDE_CITY_CODE, "query": keyword}
    return {"city": settings.city_code, "query": keyword}


async def load_more_cards(
    page: "Page",
    target: int,
    *,
    max_scrolls: int = MAX_SCROLL_ROUNDS,
    wait_seconds: float = SCROLL_WAIT_SECONDS,
) -> int:
    """温和向下滚动列表以加载更多职位卡片，连续无新增时提前停止。"""
    cards = page.locator(CARDS)
    current = await cards.count()
    if target <= 0 or current == 0 or current >= target:
        return current
    for _ in range(max(max_scrolls, 0)):
        await page.mouse.wheel(0, random.randint(680, 1080))
        if wait_seconds > 0:
            await asyncio.sleep(wait_seconds)
        next_count = await cards.count()
        if next_count <= current:
            break
        current = next_count
        if current >= target:
            break
    return current


async def read_cards(page: "Page", settings: Settings) -> list[RawJob]:
    target = min(DEFAULT_BROWSER_TARGET, settings.max_items)
    await load_more_cards(page, target)
    jobs = []
    cards = page.locator(CARDS)
    for index in range(min(await cards.count(), settings.max_items)):
        card = cards.nth(index)
        title = await _first_text(card, CARD_TITLE)
        company = await _first_text(card, CARD_COMPANY)
        if not title or not company:
            continue
        location = await _first_text(card, CARD_AREA)
        if settings.city == "全国" and location:
            parts = [
                part.strip() for part in re.split(r"[·•\-]", location, maxsplit=1) if part.strip()
            ]
            job_city = parts[0] if parts else settings.city
            district = parts[1] if len(parts) > 1 else ""
        else:
            job_city = settings.city or location
            district = location.removeprefix(settings.city).lstrip("·•- ")
        link = card.locator('a[href*="/job_detail/"]').first
        if not await link.count():
            link = card.locator("a.job-name, a.job-card-left").first
        href = await link.get_attribute("href", timeout=2000) if await link.count() else ""
        criteria = await card.locator(".job-info .tag-list li").all_inner_texts()
        tags = await card.locator(".job-card-footer .tag-list li").all_inner_texts()
        company_parts = await card.locator(".company-tag-list li").all_inner_texts()
        jobs.append(
            RawJob(
                title=title,
                company=company,
                city=job_city,
                district=district,
                raw_salary=decode_salary(await _first_text(card, CARD_SALARY)),
                active_status=await _text(card, ".boss-active-time, .active-time"),
                experience=criteria[0] if criteria else "",
                education=criteria[1] if len(criteria) > 1 else "",
                company_scale=company_parts[-1] if company_parts else "",
                raw_tags=tags,
                source_url=resolve_job_url(href or "", title, job_city),
            )
        )
    if not jobs and await cards.count():
        raise CollectionError("未能识别职位卡片，请检查页面布局。")
    return jobs


def _windows_browser_executables() -> list[Path]:
    candidates: list[Path] = []
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        candidates.append(
            Path(local_app_data) / "Google" / "Chrome" / "Application" / "chrome.exe"
        )
    candidates.extend(
        [
            Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
            Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
            Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
            Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
        ]
    )
    return [p for p in candidates if p.exists()]


async def _launch_browser_context(browser, profile: Path):
    """真 Chrome 优先，逐级降级；参数与沙箱策略由 stealth.launch_persistent 统一处理。"""
    last_error: Exception | None = None
    attempts: list[tuple[str, dict[str, object]]] = [
        ("chrome", {"channel": "chrome"}),
        ("msedge", {"channel": "msedge"}),
        *[
            (
                "edge_exe" if "edge" in exe.name.lower() else "chrome_exe",
                {"channel": None, "executable_path": str(exe)},
            )
            for exe in _windows_browser_executables()
        ],
        ("chromium", {"channel": None}),
    ]
    for subdir, extra in attempts:
        try:
            return await launch_persistent(browser, profile / subdir, **extra)
        except Exception as exc:  # noqa: BLE001 - 逐个尝试可用的浏览器内核
            last_error = exc
    raise last_error or CollectionError("未找到可用的 Chrome / Edge / Chromium 浏览器。")


async def _collect_via_api(
    settings: Settings, profile: Path, note: Callable[[str], None]
) -> list[RawJob] | None:
    """接口直连优先；任何失败都返回 None，交由浏览器路径接手。"""
    try:
        session = await boss_api.ensure_session(profile)
        items = await boss_api.search_jobs(
            build_search_params(settings), session, limit=settings.max_items
        )
    except boss_api.ApiError as exc:
        note(f"接口路径失败（{exc}），回退浏览器采集。")
        return None
    except Exception as exc:  # noqa: BLE001
        note(f"接口路径异常（{exc}），回退浏览器采集。")
        return None
    jobs = [boss_api.to_raw_job(item, settings) for item in items]
    jobs = [job for job in jobs if job.title and job.company]
    if not jobs:
        note("接口未返回可用职位，回退浏览器采集。")
        return None
    note(f"接口直连成功，取到 {len(jobs)} 条。")
    return jobs


async def collect_live(
    settings: Settings,
    profile: Path,
    on_waiting: Callable[[str], None],
    on_resumed: Callable[[], None],
    *,
    on_note: Callable[[str], None] | None = None,
) -> list[RawJob]:
    def note(message: str) -> None:
        print(f"[collector] {message}", flush=True)
        if on_note is not None:
            on_note(message)

    remaining = cooldown_remaining(profile)
    if remaining > 0:
        raise CollectionError(
            f"风控冷却中，还需 {remaining // 60} 分 {remaining % 60} 秒。"
            "同 IP 连续重试只会加重设备标记：请更换出口 IP，或等冷却结束再采集。"
        )

    # 页面层强制简历引导，但数据接口可用；默认先走接口，再回退浏览器。
    source = os.getenv("BOSS_SOURCE", "auto").strip().lower()
    if source in {"auto", "api"}:
        jobs = await _collect_via_api(settings, profile, note)
        if jobs is not None:
            return jobs
        if source == "api":
            raise CollectionError("接口直连失败，且 BOSS_SOURCE=api 已禁用浏览器回退。")

    factory, engine = playwright_factory()
    note(f"浏览器路径启动：{describe_environment(engine)}")

    query = urlencode(build_search_params(settings))
    tmp_dir = profile.parent / ".tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    os.environ["TEMP"] = str(tmp_dir)
    os.environ["TMP"] = str(tmp_dir)
    try:
        async with factory() as playwright:
            # 优先复用本机 Chrome / Edge，免去下载 150MB Chromium；每次仅加载单页并保留登录会话。
            context = await _launch_browser_context(playwright, profile)
            try:
                page = context.pages[0] if context.pages else await context.new_page()
                await page.bring_to_front()
                if warmup_enabled():
                    # 冷启动直冲深链是机器特征；先走首页建立 referer 与 cookie 链。
                    await warmup(page)
                await dwell()
                await page.goto(
                    f"{SEARCH_URL}?{query}", wait_until="domcontentloaded", timeout=30000
                )
                challenged = security_hit(page.url)
                if challenged:
                    seconds = mark_cooldown(profile)
                    note(f"已命中安全验证，进入 {seconds}s 冷却；等待人工验证通过后自动解除。")
                await wait_for_results(
                    page,
                    on_waiting,
                    on_resumed,
                    verification_seconds=float(os.getenv("BOSS_VERIFY_WAIT", "120")),
                )
                if challenged:
                    clear_cooldown(profile)
                await before_read(page)
                return await read_cards(page, settings)
            finally:
                await context.close()
    except (CollectionError, VerificationRequired):
        raise
    except Exception as exc:
        # 兼容 patchright 与原生 playwright 两套 Error 类型。
        traceback.print_exc()
        first_line = str(exc).strip().splitlines()[0][:180] if str(exc).strip() else ""
        detail = (
            f"浏览器采集失败（{first_line}），请检查本地 Chrome/Edge 浏览器、窗口和网络连接。"
            if first_line
            else "浏览器采集失败，请检查本地 Chrome/Edge 浏览器、窗口和网络连接。"
        )
        raise CollectionError(detail) from exc
