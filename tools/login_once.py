"""一次性登录引导：确保持久化 profile 里有可用的登录态。

采集走 `/wapi/zpgeek/search/joblist.json` 接口，只需要有效登录 cookie，
不需要页面上的简历引导流程走完。本脚本开窗口让你扫码，然后**用接口本身**
验证登录态是否真的可用（code=0 且返回职位），比看 cookie 名称可靠。

用法（在项目根目录）：
    .venv\\Scripts\\python tools\\login_once.py

等待时长用 BOSS_LOGIN_WAIT 调整（默认 300 秒）。
"""

from __future__ import annotations

import asyncio
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if os.name == "nt":
    os.system("chcp 65001 > nul")
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

from backend.stealth import launch_persistent, playwright_factory

LOGIN_URL = "https://www.zhipin.com/web/user/?ka=header-login"
PROBE_URL = "/wapi/zpgeek/search/joblist.json?scene=1&query=Python&city=101010100&page=1&pageSize=1"
PROFILE = ROOT / "data" / "browser_profile"

# 在页面里用同一套 cookie 打接口，直接读业务码。
PROBE_JS = """
async (url) => {
  try {
    const res = await fetch(url, { credentials: 'include' });
    const data = await res.json();
    return { status: res.status, code: data.code, count: ((data.zpData || {}).jobList || []).length };
  } catch (e) {
    return { error: String(e) };
  }
}
"""


async def _probe(page) -> dict:
    try:
        return await page.evaluate(PROBE_JS, PROBE_URL)
    except Exception:  # noqa: BLE001 - 页面切换瞬间探测失败属正常
        return {}


async def _run() -> int:
    tmp = ROOT / "data" / ".tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ["TEMP"] = str(tmp)
    os.environ["TMP"] = str(tmp)

    wait_seconds = float(os.getenv("BOSS_LOGIN_WAIT", "300"))
    factory, engine = playwright_factory()
    print(f"[login] 引擎={engine}，profile={PROFILE}")

    async with factory() as playwright:
        context = await launch_persistent(playwright, PROFILE / "chrome", channel="chrome")
        try:
            page = context.pages[0] if context.pages else await context.new_page()
            await page.bring_to_front()
            await page.goto(LOGIN_URL, wait_until="domcontentloaded", timeout=30000)
            print("\n请在浏览器窗口中扫码登录（手机 BOSS 直聘 App）。")
            print("只需登录，简历引导页的步骤可以不管。")
            print(f"最多等待 {wait_seconds:.0f} 秒……\n")

            deadline = time.monotonic() + wait_seconds
            while time.monotonic() < deadline:
                result = await _probe(page)
                if result.get("code") == 0:
                    print(f"[login] 登录态可用（接口返回 {result.get('count')} 条样例）。")
                    print("[login] 可以跑采集了：.venv\\Scripts\\python tools\\try_collect.py")
                    return 0
                if result:
                    print(f"[login] 接口尚未放行：{result}，继续等待……")
                await asyncio.sleep(3)

            print("[login] 等待超时，未获得可用登录态。重跑本脚本即可继续。")
            return 1
        finally:
            await context.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_run()))
