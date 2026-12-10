"""反自动化环境加固。

思路不是伪造指纹，而是消除「自证自动化」的信号：

1. 用 patchright 取代原生 playwright，关掉 CDP `Runtime.enable` 侧信道；
2. 真 Chrome + 持久化 profile，插件/字体/GPU 白名单天然一致，不需要造假；
3. 补齐 locale / timezone / color-scheme，并与出口 IP 归属地保持一致；
4. 显式绕开系统代理，避免 Clash 这类共享出口把 IP 信誉打脏；
5. 首页预热 + 贝塞尔轨迹 + 随机停顿，补齐行为层。

所有开关走环境变量，默认值即「本机能跑得通的最稳配置」。
"""

from __future__ import annotations

import asyncio
import json
import os
import random
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

if TYPE_CHECKING:
    from playwright.async_api import Page

BOSS_HOME = "https://www.zhipin.com/"

# 命中即判定被风控挑战
SECURITY_PATH_HINTS = (
    "/web/passport/zp/security",
    "/security.html",
    "/security/",
    "/captcha",
    "/verify",
    "/web/user/",
)

# 只保留真正必要的启动参数。参数越多，指纹越容易和默认 Chrome 产生差异。
CHROME_ARGS = [
    "--disable-blink-features=AutomationControlled",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-infobars",
    "--start-maximized",
]


def _truthy(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _num(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, "").strip() or default)
    except ValueError:
        return default


# ── 引擎选择 ─────────────────────────────────────────────────────────────


def playwright_factory():
    """优先 patchright（无 CDP 侧信道），退回原生 playwright。

    返回 (async_playwright 工厂, 引擎名)。
    """
    try:
        from patchright.async_api import async_playwright  # type: ignore[import-not-found]

        return async_playwright, "patchright"
    except ImportError:
        from playwright.async_api import async_playwright

        return async_playwright, "playwright"


# ── 代理编排 ─────────────────────────────────────────────────────────────


def proxy_payload() -> dict[str, str] | None:
    """BOSS_PROXY 形如 http://user:pass@host:port 或 socks5://host:port。

    住宅代理通常用用户名后缀控制粘性会话，可用 {session} 占位符：
    BOSS_PROXY=http://u-session-{session}:p@host:port
    BOSS_PROXY_SESSION=radar01
    """
    raw = os.getenv("BOSS_PROXY", "").strip()
    if not raw:
        return None
    session = os.getenv("BOSS_PROXY_SESSION", "").strip()
    if session:
        raw = raw.replace("{session}", session)
    parts = urlsplit(raw if "://" in raw else f"http://{raw}")
    if not parts.hostname:
        return None
    server = f"{parts.scheme}://{parts.hostname}"
    if parts.port:
        server = f"{server}:{parts.port}"
    payload = {"server": server}
    if parts.username:
        payload["username"] = parts.username
    if parts.password:
        payload["password"] = parts.password
    return payload


def launch_options() -> dict[str, Any]:
    """统一 launch_persistent_context 参数。"""
    options: dict[str, Any] = {
        "headless": _truthy("BOSS_HEADLESS", False),
        "no_viewport": True,
        "locale": os.getenv("BOSS_LOCALE", "zh-CN"),
        "timezone_id": os.getenv("BOSS_TIMEZONE", "Asia/Shanghai"),
        "color_scheme": "light",
        "java_script_enabled": True,
        "args": list(CHROME_ARGS),
    }
    proxy = proxy_payload()
    if proxy is not None:
        options["proxy"] = proxy
    elif _truthy("BOSS_DIRECT", True):
        # 默认直连，绕开 127.0.0.1:7890 这类系统代理的共享出口。
        options["args"] = [*options["args"], "--no-proxy-server"]
    return options


def warmup_enabled() -> bool:
    return _truthy("BOSS_WARMUP", True)


# ── 启动器：沙箱自动降级 ─────────────────────────────────────────────────

# 传 --no-sandbox 会让 Chrome 顶部挂一条「不受支持的命令行标记」横幅，既是视觉噪音
# 也是自动化特征；但高权限进程里 Chrome 沙箱起不来，只能降级。这里先试沙箱，
# 失败则回退并记住结果，避免每次多付一次启动开销。
_SANDBOX_OK: bool | None = None


def sandbox_candidates() -> list[bool]:
    return [_SANDBOX_OK] if _SANDBOX_OK is not None else [True, False]


def remember_sandbox(ok: bool) -> None:
    global _SANDBOX_OK
    _SANDBOX_OK = ok


async def launch_persistent(
    playwright: Any,
    profile_dir: Path,
    *,
    channel: str | None = "chrome",
    **extra: Any,
) -> Any:
    """统一入口：真 Chrome/Edge/Chromium + 持久化 profile + 沙箱自动降级。"""
    profile_dir = Path(profile_dir)
    profile_dir.mkdir(parents=True, exist_ok=True)
    base = launch_options()
    base.update(extra)
    if channel:
        base["channel"] = channel
    last_error: Exception | None = None
    for sandbox in sandbox_candidates():
        try:
            context = await playwright.chromium.launch_persistent_context(
                profile_dir, chromium_sandbox=sandbox, **base
            )
        except Exception as exc:  # noqa: BLE001 - 沙箱不可用时降级重试
            last_error = exc
            continue
        remember_sandbox(sandbox)
        return context
    raise last_error or RuntimeError("浏览器启动失败。")


def describe_environment(engine: str) -> str:
    proxy = proxy_payload()
    if proxy is not None:
        hop = "住宅/粘性代理 " + proxy["server"]
    elif _truthy("BOSS_DIRECT", True):
        hop = "直连（已禁用系统代理）"
    else:
        hop = "跟随系统代理（IP 信誉可能已被污染）"
    warm = "开" if _truthy("BOSS_WARMUP", True) else "关"
    headless = "无头" if _truthy("BOSS_HEADLESS", False) else "可见窗口"
    return f"引擎={engine} · 出口={hop} · 预热={warm} · 模式={headless}"


# ── 行为层 ───────────────────────────────────────────────────────────────


async def dwell(lo: float = 0.6, hi: float = 1.8) -> None:
    await asyncio.sleep(random.uniform(lo, hi))


async def _window_size(page: Page) -> tuple[int, int]:
    try:
        size = await page.evaluate("() => ({ w: window.innerWidth, h: window.innerHeight })")
    except Exception:  # noqa: BLE001 - 取不到尺寸就用安全默认值
        return 1440, 900
    width = int(size["w"]) if isinstance(size, dict) else 0
    height = int(size["h"]) if isinstance(size, dict) else 0
    if width > 320 and height > 240:
        return width, height
    return 1440, 900


async def drift_mouse(page: Page, moves: int = 2) -> None:
    """二次贝塞尔轨迹，避免瞬移特征。"""
    width, height = await _window_size(page)
    for _ in range(max(moves, 1)):
        x1 = random.randint(60, width - 60)
        y1 = random.randint(60, height - 60)
        x2 = random.randint(60, width - 60)
        y2 = random.randint(60, height - 60)
        cx = (x1 + x2) / 2 + random.uniform(-120, 120)
        cy = (y1 + y2) / 2 + random.uniform(-90, 90)
        steps = random.randint(18, 32)
        for index in range(steps + 1):
            t = index / steps
            x = (1 - t) ** 2 * x1 + 2 * (1 - t) * t * cx + t * t * x2
            y = (1 - t) ** 2 * y1 + 2 * (1 - t) * t * cy + t * t * y2
            await page.mouse.move(x, y)
            await asyncio.sleep(random.uniform(0.008, 0.024))
        await dwell(0.12, 0.45)


async def scroll(page: Page, times: int = 2) -> None:
    for _ in range(max(times, 0)):
        await page.mouse.wheel(0, random.randint(240, 780))
        await dwell(0.3, 1.0)


async def warmup(page: Page, home: str = BOSS_HOME) -> bool:
    """先走首页，建立正常 referer 链和 cookie，再进深链搜索页。

    冷启动直接访问 /web/geek/jobs 是最显眼的机器特征之一。
    """
    try:
        await page.goto(home, wait_until="domcontentloaded", timeout=25000)
    except Exception:  # noqa: BLE001 - 首页打不开就放弃预热，不阻塞采集
        return False
    await dwell(1.2, 2.6)
    await drift_mouse(page, moves=random.randint(1, 2))
    await scroll(page, times=random.randint(1, 2))
    await dwell(0.8, 1.9)
    return True


async def before_read(page: Page) -> None:
    """读列表前轻微滚动，降低「页面一稳定就整屏抓取」的特征。"""
    await drift_mouse(page, moves=1)
    await scroll(page, times=random.randint(1, 2))
    await dwell(0.4, 1.2)


# ── 风控判定与冷却 ───────────────────────────────────────────────────────


def security_hit(url: str) -> bool:
    parts = urlsplit(url)
    path = parts.path.lower()
    query = parts.query.lower()
    if "_security_check=" in query:
        return True
    return any(hint in path for hint in SECURITY_PATH_HINTS)


_COOLDOWN_FILE = ".risk-cooldown.json"


def cooldown_seconds() -> int:
    return int(_num("BOSS_COOLDOWN_SECONDS", 1800))


def cooldown_remaining(profile: Path) -> int:
    """同 IP 连撞会把设备标记坐实，命中后强制冷却。"""
    path = profile.parent / _COOLDOWN_FILE
    try:
        until = float(json.loads(path.read_text(encoding="utf-8")).get("until", 0))
    except (OSError, ValueError, TypeError):
        return 0
    return max(0, int(until - time.time()))


def mark_cooldown(profile: Path) -> int:
    seconds = cooldown_seconds()
    path = profile.parent / _COOLDOWN_FILE
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"until": time.time() + seconds, "at": time.strftime("%Y-%m-%d %H:%M:%S")}
        path.write_text(json.dumps(payload), encoding="utf-8")
    except OSError:
        pass
    return seconds


def clear_cooldown(profile: Path) -> None:
    (profile.parent / _COOLDOWN_FILE).unlink(missing_ok=True)


# ── 指纹自检 ─────────────────────────────────────────────────────────────

PROBE_JS = r"""
() => {
  const safe = (fn) => { try { return fn() } catch (e) { return 'ERR:' + e.message } };
  const gl = document.createElement('canvas').getContext('webgl');
  const dbg = gl && gl.getExtension('WEBGL_debug_renderer_info');
  let cdpLeak = false;
  safe(() => {
    const orig = Error.prepareStackTrace;
    Error.prepareStackTrace = (err, frames) => {
      try {
        cdpLeak = frames.some((f) => /__playwright|__puppeteer|__pw_/i.test(String(f.getFileName() || '')));
      } catch (e) { /* ignore */ }
      return orig ? orig(err, frames) : '';
    };
    void new Error('probe').stack;
    Error.prepareStackTrace = orig;
  });
  return {
    webdriver: safe(() => navigator.webdriver),
    plugins: safe(() => navigator.plugins.length),
    languages: safe(() => navigator.languages),
    platform: safe(() => navigator.platform),
    chromeObj: safe(() => typeof window.chrome === 'object' && window.chrome !== null),
    chromeCsi: safe(() => typeof window.chrome.csi === 'function'),
    ua: safe(() => navigator.userAgent),
    webglRenderer: dbg ? safe(() => gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL)) : 'no_ext',
    chromeGap: safe(() => window.outerHeight - window.innerHeight),
    cdpLeak
  };
}
"""


async def fingerprint(page: Page) -> dict[str, Any]:
    try:
        return await page.evaluate(PROBE_JS)
    except Exception as exc:  # noqa: BLE001 - 诊断脚本要如实回报失败原因
        return {"error": str(exc)}


def judge(probe: dict[str, Any]) -> dict[str, bool]:
    renderer = str(probe.get("webglRenderer", ""))
    languages = probe.get("languages")
    gap = probe.get("chromeGap")
    return {
        "navigator.webdriver 已隐藏": probe.get("webdriver") not in (True,),
        "plugins 非空": isinstance(probe.get("plugins"), int) and probe["plugins"] > 0,
        "languages 非空": isinstance(languages, list) and len(languages) > 0,
        # 普通页面里 window.chrome.runtime 本就是 undefined，只有 chrome 对象/Csi 才可信。
        "chrome 对象存在": probe.get("chromeObj") is True,
        "chrome.csi 存在": probe.get("chromeCsi") is True,
        "UA 无 HeadlessChrome": "HeadlessChrome" not in str(probe.get("ua", "")),
        "WebGL 非软件渲染": "SwiftShader" not in renderer and renderer != "no_ext",
        "窗口装饰存在": isinstance(gap, int) and gap > 0,
        "无 CDP 注入泄露": probe.get("cdpLeak") is not True,
    }
