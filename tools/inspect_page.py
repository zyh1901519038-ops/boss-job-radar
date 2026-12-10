"""打开搜索页并如实记录落点，用于判断「风控」还是「登录墙」。

用法：
    .venv\\Scripts\\python tools\\inspect_page.py
    .venv\\Scripts\\python tools\\inspect_page.py --pilot       # 用真实采集 profile
    .venv\\Scripts\\python tools\\inspect_page.py --url "..."
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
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

from backend.stealth import (
    drift_mouse,
    dwell,
    launch_persistent,
    playwright_factory,
    scroll,
    warmup,
)

DEFAULT_URL = "https://www.zhipin.com/web/geek/jobs?city=101010100&query=Python"
MARKERS = {
    "登录弹窗": (".login-dialog", ".login-register-content", "扫码登录", "微信扫码"),
    "安全验证": ("#nc_1_wrapper", ".nc-container", ".geetest_panel", "请完成安全验证"),
    "职位卡片": (".job-card-wrapper", ".job-card-box"),
    "无结果": ("暂无相关职位",),
}


async def _run(profile: Path, url: str, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    tmp = ROOT / "data" / ".tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ["TEMP"] = str(tmp)
    os.environ["TMP"] = str(tmp)

    factory, engine = playwright_factory()
    print(f"[inspect] 引擎={engine} profile={profile}")

    async with factory() as playwright:
        context = await launch_persistent(playwright, profile / "chrome", channel="chrome")
        try:
            page = context.pages[0] if context.pages else await context.new_page()
            await page.bring_to_front()
            await warmup(page)
            await dwell()
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await dwell(1.2, 2.4)
            await drift_mouse(page, 1)
            await scroll(page, 1)

            print(f"[inspect] 落点 URL: {page.url}")
            print(f"[inspect] 标题    : {await page.title()}")
            for label, selectors in MARKERS.items():
                hits = []
                for selector in selectors:
                    locator = (
                        page.locator(selector)
                        if selector.startswith((".", "#"))
                        else page.get_by_text(selector, exact=False)
                    )
                    try:
                        visible = await locator.first.is_visible()
                    except Exception:  # noqa: BLE001 - 元素探测失败按未命中处理
                        visible = False
                    if visible:
                        hits.append(selector)
                print(f"[inspect] {label:<6}: {'命中 ' + ', '.join(hits) if hits else '无'}")

            body = (await page.inner_text("body"))[:400].replace("\n", " ")
            print(f"[inspect] 正文摘要: {body}")

            shot = out / "landing.png"
            await page.screenshot(path=str(shot), full_page=False)
            print(f"[inspect] 截图    : {shot}")
            return 0
        finally:
            await context.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="搜索页落点诊断")
    parser.add_argument("--pilot", action="store_true", help="使用真实采集 profile")
    parser.add_argument("--url", default=DEFAULT_URL)
    args = parser.parse_args()

    profile = (ROOT / "data" / ("browser_profile" if args.pilot else "diag_profile"))
    raise SystemExit(asyncio.run(_run(profile, args.url, ROOT / "data" / "diag")))


if __name__ == "__main__":
    main()
