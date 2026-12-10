"""BOSS 搜索接口直连采集。

页面 `/web/geek/jobs` 现在会强制跳转简历引导页（`/web/geek/guide`），但数据接口
`/wapi/zpgeek/search/joblist.json` 在登录态有效时可以直接调用，返回结构化的
`zpData.jobList`。因此采集不必再加载列表页：

1. 用持久化 profile 低频刷新会话（UA + cookies），默认 15 分钟内复用；
2. 用 httpx 携带同一套 cookie 翻页，不再触发页面级脚本与反自动化检测；
3. 接口报错时抛 :class:`ApiError`，由 collector 决定是否回退到浏览器路径。
"""

from __future__ import annotations

import asyncio
import json
import os
import random
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import httpx

from .models import RawJob
from .stealth import launch_persistent, playwright_factory

if TYPE_CHECKING:
    from .config import Settings

API_HOST = "https://www.zhipin.com"
JOBLIST_API = f"{API_HOST}/wapi/zpgeek/search/joblist.json"
HOME_URL = f"{API_HOST}/"
SESSION_FILE = ".session.json"
PAGE_SIZE = 30


class ApiError(Exception):
    """接口层失败：会话失效、被拦或返回异常结构。"""

    def __init__(self, message: str, code: int | None = None):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Session:
    user_agent: str
    cookies: dict[str, str]
    captured_at: float

    def fresh(self, ttl: float) -> bool:
        return bool(self.user_agent) and bool(self.cookies) and time.time() - self.captured_at < ttl


def _session_path(profile: Path) -> Path:
    return profile.parent / SESSION_FILE


def load_cached_session(profile: Path) -> Session | None:
    try:
        data = json.loads(_session_path(profile).read_text(encoding="utf-8"))
        return Session(
            user_agent=str(data["user_agent"]),
            cookies={str(k): str(v) for k, v in dict(data["cookies"]).items()},
            captured_at=float(data["captured_at"]),
        )
    except (OSError, KeyError, TypeError, ValueError):
        return None


def save_session(profile: Path, session: Session) -> None:
    path = _session_path(profile)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "user_agent": session.user_agent,
            "cookies": session.cookies,
            "captured_at": session.captured_at,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


async def capture_session(profile: Path) -> Session:
    """开一次浏览器首页，取回 UA 与 cookie 后立刻关闭。

    只访问首页、不加载列表页，既刷新了 `__zp_stoken__`，又不会撞页面级风控。
    """
    tmp_dir = profile.parent / ".tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    os.environ["TEMP"] = str(tmp_dir)
    os.environ["TMP"] = str(tmp_dir)

    factory, _engine = playwright_factory()
    profile_dir = profile / "chrome"
    profile_dir.mkdir(parents=True, exist_ok=True)

    async with factory() as playwright:
        context = await launch_persistent(playwright, profile_dir, channel="chrome")
        try:
            page = context.pages[0] if context.pages else await context.new_page()
            await page.goto(HOME_URL, wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_timeout(1800)
            user_agent = str(await page.evaluate("() => navigator.userAgent"))
            cookies = await context.cookies(API_HOST)
        finally:
            await context.close()

    jar = {str(c["name"]): str(c["value"]) for c in cookies if c.get("name")}
    if not jar:
        raise ApiError("未能从浏览器读取 cookie，可能未登录或浏览器启动失败。")
    session = Session(user_agent=user_agent, cookies=jar, captured_at=time.time())
    save_session(profile, session)
    return session


def session_ttl() -> float:
    try:
        return float(os.getenv("BOSS_SESSION_TTL", "900"))
    except ValueError:
        return 900.0


async def ensure_session(profile: Path, *, force: bool = False) -> Session:
    cached = None if force else load_cached_session(profile)
    if cached is not None and cached.fresh(session_ttl()):
        return cached
    return await capture_session(profile)


def request_headers(session: Session) -> dict[str, str]:
    return {
        "User-Agent": session.user_agent,
        "Referer": f"{API_HOST}/web/geek/jobs",
        "Accept": "application/json, text/plain, */*",
        "x-requested-with": "XMLHttpRequest",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }


async def search_jobs(
    params: dict[str, str],
    session: Session,
    *,
    limit: int,
    page_size: int = PAGE_SIZE,
) -> list[dict[str, Any]]:
    """分页拉取 joblist，最多返回 limit 条原始记录。"""
    collected: list[dict[str, Any]] = []
    page = 1
    async with httpx.AsyncClient(
        headers=request_headers(session),
        cookies=session.cookies,
        timeout=15,
        follow_redirects=False,
    ) as client:
        while len(collected) < limit:
            size = min(page_size, limit - len(collected))
            query = {**params, "scene": "1", "page": str(page), "pageSize": str(size)}
            response = await client.get(JOBLIST_API, params=query)
            if response.status_code != 200:
                raise ApiError(f"joblist 返回 HTTP {response.status_code}")
            try:
                data = response.json()
            except ValueError as exc:
                raise ApiError("joblist 返回非 JSON，可能被风控拦截。") from exc
            code = data.get("code")
            if code != 0:
                message = str(data.get("message") or "").strip()
                raise ApiError(
                    f"joblist 业务码 {code}：{message or '未知错误'}",
                    code=int(code) if isinstance(code, int) else None,
                )
            payload = data.get("zpData") or {}
            batch = payload.get("jobList") or []
            if not batch:
                break
            collected.extend(batch)
            if not payload.get("hasMore") or len(batch) < size:
                break
            page += 1
            await asyncio.sleep(random.uniform(0.3, 0.9))
    return collected[:limit]


def _district(item: dict[str, Any]) -> str:
    area = str(item.get("areaDistrict") or "").strip()
    business = str(item.get("businessDistrict") or "").strip()
    if business and business != area:
        return f"{area}·{business}" if area else business
    return area


def _tags(item: dict[str, Any]) -> list[str]:
    skills = [str(s).strip() for s in item.get("skills") or [] if str(s).strip()]
    if skills:
        return skills[:10]
    return [str(t).strip() for t in item.get("jobLabels") or [] if str(t).strip()][:10]


def _detail_url(item: dict[str, Any], title: str, city: str) -> str:
    job_id = str(item.get("encryptJobId") or "").strip()
    security_id = str(item.get("securityId") or "").strip()
    if job_id:
        suffix = f"?securityId={security_id}" if security_id else ""
        return f"{API_HOST}/job_detail/{job_id}.html{suffix}"
    from .config import resolve_job_url

    return resolve_job_url("", title, city)


def to_raw_job(item: dict[str, Any], settings: Settings) -> RawJob:
    title = str(item.get("jobName") or "").strip()
    company = str(item.get("brandName") or "").strip()
    city = str(item.get("cityName") or settings.city).strip()
    return RawJob(
        title=title,
        company=company,
        city=city,
        district=_district(item),
        raw_salary=str(item.get("salaryDesc") or "").strip(),
        active_status="在线" if item.get("bossOnline") else "",
        experience=str(item.get("jobExperience") or "").strip(),
        education=str(item.get("jobDegree") or "").strip(),
        company_scale=str(item.get("brandScaleName") or "").strip(),
        raw_tags=_tags(item),
        source_url=_detail_url(item, title, city),
    )
