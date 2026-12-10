"""登录态周检。

BOSS 的 `zp_at` 会自然过期（数天到数周），失效后接口返回非 0 业务码，
定时采集会持续失败而不自知。本模块用真实请求验证登录态：

1. 优先复用磁盘上的会话缓存直连探测，不开浏览器（周检通常零成本）；
2. 缓存不可用或探测失败时，才开一次首页刷新会话再探；
3. 仍然失败即判定失效，写入告警，等人工跑 ``tools/login_once.py``。

服务启动时的快速探测传 ``allow_refresh=False``：只读缓存，探测不出结果就
返回 ``skipped``，绝不误报失效，也不会在用户桌面上弹浏览器窗口。
"""

from __future__ import annotations

from pathlib import Path

from . import boss_api
from .config import NATIONWIDE_CITY_CODE
from .models import SessionCheck
from .storage import now_text

# 周检只需要一次极轻量的请求，用最常见的城市与关键词即可。
PROBE_PARAMS: dict[str, str] = {"city": NATIONWIDE_CITY_CODE, "query": "运营"}


def stale_message(code: int | None) -> str:
    suffix = f"（业务码 {code}）" if code is not None else ""
    return (
        f"BOSS 登录态已失效{suffix}，定时采集会持续失败。"
        "请在本机运行 python tools/login_once.py 重新扫码登录，恢复后该提示自动消失。"
    )


def _code_of(exc: boss_api.ApiError) -> int | None:
    return exc.code


async def _probe_once(session: boss_api.Session) -> None:
    await boss_api.search_jobs(PROBE_PARAMS, session, limit=1, page_size=1)


async def probe_session(profile: Path, *, allow_refresh: bool = True) -> SessionCheck:
    """探测登录态；``allow_refresh=False`` 时纯读缓存，不启动浏览器。"""
    checked_at = now_text()

    cached = boss_api.load_cached_session(profile)
    if cached is not None:
        try:
            await _probe_once(cached)
        except boss_api.ApiError:
            pass
        except Exception:  # noqa: BLE001 - 网络抖动按“待复核”处理
            return SessionCheck(
                checked_at=checked_at,
                ok=True,
                stage="skipped",
                message="网络异常，本轮未得出结论。",
            )
        else:
            return SessionCheck(
                checked_at=checked_at,
                ok=True,
                stage="cached",
                message="登录态有效（复用缓存会话）。",
            )

    if not allow_refresh:
        return SessionCheck(
            checked_at=checked_at,
            ok=True,
            stage="skipped",
            message="未找到可用的会话缓存，等待每周例行检查或手动触发。",
        )

    try:
        session = await boss_api.capture_session(profile)
    except boss_api.ApiError as exc:
        return SessionCheck(
            checked_at=checked_at,
            ok=False,
            stage="expired",
            message=f"无法建立会话：{exc}",
        )
    except Exception as exc:  # noqa: BLE001 - 浏览器启动失败也要回报，不静默
        return SessionCheck(
            checked_at=checked_at,
            ok=False,
            stage="expired",
            message=f"浏览器启动失败：{exc}",
        )

    try:
        await _probe_once(session)
    except boss_api.ApiError as exc:
        return SessionCheck(
            checked_at=checked_at,
            ok=False,
            stage="expired",
            code=_code_of(exc),
            message=stale_message(_code_of(exc)),
        )
    return SessionCheck(
        checked_at=checked_at,
        ok=True,
        stage="refreshed",
        message="登录态有效（已刷新会话）。",
    )
