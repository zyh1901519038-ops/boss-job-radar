import asyncio
import os
import re
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlencode, urlsplit

from .config import CITY_CODES, NATIONWIDE_CITY_CODE, Settings, resolve_job_url
from .models import RawJob

if TYPE_CHECKING:
    from playwright.async_api import Locator, Page

SEARCH_URL = "https://www.zhipin.com/web/geek/jobs"
CARDS = ".job-card-wrapper, .job-card-box"
VERIFY_SELECTORS = (
    "#nc_1_wrapper",
    ".nc-container",
    ".geetest_panel",
    ".captcha-wrapper",
    'iframe[src*="captcha"]',
    ".login-dialog",
    ".login-register-content",
)


class VerificationRequired(Exception):
    pass


class CollectionError(Exception):
    pass


async def detect_verification(page: "Page") -> str | None:
    parsed = urlsplit(page.url)
    path = parsed.path.lower()
    query = parsed.query.lower()
    if any(
        part in path
        for part in ("/login", "/web/user", "/security", "/captcha", "/verify")
    ) or "_security_check=" in query:
        return "请在浏览器中完成登录或安全验证。"
    for selector in VERIFY_SELECTORS:
        if await page.locator(selector).first.is_visible():
            return "请在浏览器中完成登录或安全验证。"
    for message in (
        "请完成安全验证",
        "请完成滑块验证",
        "请先登录后查看",
        "微信扫码",
        "扫码登录",
    ):
        if await page.get_by_text(message, exact=False).first.is_visible():
            return "请在浏览器中完成登录或安全验证。"
    return None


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
        message = await detect_verification(page)
        now = loop.time()
        if message and verification_deadline is None:
            verification_deadline = now + verification_seconds
            on_waiting(message)
        if not message and (
            await page.locator(CARDS).first.is_visible()
            or await page.get_by_text("暂无相关职位", exact=False).first.is_visible()
        ):
            if verification_deadline is not None:
                on_resumed()
            return
        if verification_deadline is not None and now >= verification_deadline:
            raise VerificationRequired("人工验证等待超时，已保留历史岗位。")
        if verification_deadline is None and now >= loading_deadline:
            raise CollectionError("职位列表未能加载，请检查网络或网页显示。")
        deadline = verification_deadline if verification_deadline is not None else loading_deadline
        await asyncio.sleep(min(interval, max(0, deadline - now)))


async def _text(card: "Locator", selector: str) -> str:
    element = card.locator(selector).first
    return (await element.inner_text(timeout=2000)).strip() if await element.count() else ""


def build_search_params(settings: Settings) -> dict[str, str]:
    city = settings.city.strip()
    keyword = settings.keyword.strip()
    if city and city not in CITY_CODES:
        if city not in keyword:
            keyword = f"{city} {keyword}".strip()
        return {"city": NATIONWIDE_CITY_CODE, "query": keyword}
    return {"city": settings.city_code, "query": keyword}


async def read_cards(page: "Page", settings: Settings) -> list[RawJob]:
    jobs = []
    cards = page.locator(CARDS)
    for index in range(min(await cards.count(), settings.max_items)):
        card = cards.nth(index)
        title = await _text(card, ".job-name")
        company = await _text(card, ".company-name")
        if not title or not company:
            continue
        location = await _text(card, ".job-area")
        if settings.city == "全国" and location:
            parts = [part.strip() for part in re.split(r"[·•\-]", location, maxsplit=1) if part.strip()]
            job_city = parts[0] if parts else settings.city
            district = parts[1] if len(parts) > 1 else ""
        else:
            job_city = settings.city
            district = location.removeprefix(settings.city).lstrip("·•- ")
        link = card.locator('a[href*="/job_detail/"]').first
        if not await link.count():
            link = card.locator("a.job-card-left, a.job-name").first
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
                raw_salary=await _text(card, ".salary"),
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
    last_error: Exception | None = None
    attempts: list[tuple[str, dict[str, object]]] = [
        ("chrome", {"headless": False, "channel": "chrome"}),
        ("msedge", {"headless": False, "channel": "msedge"}),
        *[
            (
                "edge_exe" if "edge" in exe.name.lower() else "chrome_exe",
                {"headless": False, "executable_path": str(exe)},
            )
            for exe in _windows_browser_executables()
        ],
        ("chromium", {"headless": False}),
    ]
    for subdir, kwargs in attempts:
        browser_profile = profile / subdir
        browser_profile.mkdir(parents=True, exist_ok=True)
        try:
            context = await browser.chromium.launch_persistent_context(
                browser_profile,
                viewport=None,
                ignore_default_args=["--enable-automation"],
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-first-run",
                    "--no-default-browser-check",
                ],
                **kwargs,
            )
            await context.add_init_script(
                "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
            )
            return context
        except Exception as exc:
            last_error = exc
    raise last_error or CollectionError("未找到可用的 Chrome / Edge / Chromium 浏览器。")


async def collect_live(
    settings: Settings,
    profile: Path,
    on_waiting: Callable[[str], None],
    on_resumed: Callable[[], None],
) -> list[RawJob]:
    try:
        from playwright.async_api import Error, async_playwright
    except ImportError as exc:
        raise CollectionError("请使用本地启动脚本安装 Playwright 和浏览器驱动。") from exc

    query = urlencode(build_search_params(settings))
    tmp_dir = profile.parent / ".tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    os.environ["TEMP"] = str(tmp_dir)
    os.environ["TMP"] = str(tmp_dir)
    try:
        async with async_playwright() as browser:
            # 优先复用本机 Chrome / Edge，免去下载 150MB Chromium；每次仅加载单页并保留登录会话。
            context = await _launch_browser_context(browser, profile)
            try:
                page = context.pages[0] if context.pages else await context.new_page()
                await page.bring_to_front()
                await page.goto(
                    f"{SEARCH_URL}?{query}", wait_until="domcontentloaded", timeout=25000
                )
                await wait_for_results(page, on_waiting, on_resumed)
                return await read_cards(page, settings)
            finally:
                await context.close()
    except Error as exc:
        traceback.print_exc()
        first_line = str(exc).strip().splitlines()[0][:180] if str(exc).strip() else ""
        detail = (
            f"浏览器采集失败（{first_line}），请检查本地 Chrome/Edge 浏览器、窗口和网络连接。"
            if first_line
            else "浏览器采集失败，请检查本地 Chrome/Edge 浏览器、窗口和网络连接。"
        )
        raise CollectionError(detail) from exc
