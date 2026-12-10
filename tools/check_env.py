"""采集环境自检：开跑之前确认浏览器没在裸奔。

用法（在项目根目录）：
    .venv\\Scripts\\python tools\\check_env.py           # 自建诊断 profile
    .venv\\Scripts\\python tools\\check_env.py --pilot   # 用真实采集 profile 预热

输出每一项 PASS/FAIL，FAIL 就是会被风控抓的点；同时把 sannysoft 全页截图存到
data/diag/sannysoft.png，图里红色行即残留检测项。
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
    # 控制台默认代码页是 936，直接写 UTF-8 中文会花屏。
    os.system("chcp 65001 > nul")
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

from backend.stealth import (
    BOSS_HOME,
    describe_environment,
    fingerprint,
    judge,
    launch_persistent,
    playwright_factory,
)


def _picked_profile(pilot: bool) -> tuple[Path, Path]:
    data_dir = ROOT / "data"
    if pilot:
        return data_dir / "browser_profile", data_dir / "diag"
    return data_dir / "diag_profile", data_dir / "diag"


async def _run(profile_root: Path, out_dir: Path) -> int:
    out_dir.mkdir(exist_ok=True)
    # 与 backend.collector 保持一致：临时目录放项目内，避开受管 Temp。
    tmp_dir = ROOT / "data" / ".tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    os.environ["TEMP"] = str(tmp_dir)
    os.environ["TMP"] = str(tmp_dir)
    factory, engine = playwright_factory()
    print(f"[check] {describe_environment(engine)}")
    print(f"[check] profile = {profile_root}")

    async with factory() as playwright:
        context = await launch_persistent(playwright, profile_root / "chrome", channel="chrome")
        try:
            page = context.pages[0] if context.pages else await context.new_page()
            await page.goto(BOSS_HOME, wait_until="domcontentloaded", timeout=25000)
            probe = await fingerprint(page)
            verdict = judge(probe)

            print("\n--- 指纹 ---")
            for key, value in probe.items():
                print(f"  {key}: {value}")

            print("\n--- 判定 ---")
            failed = 0
            for key, ok in verdict.items():
                print(f"  {'PASS' if ok else 'FAIL'}  {key}")
                failed += 0 if ok else 1

            try:
                await page.goto("https://bot.sannysoft.com/", wait_until="domcontentloaded")
                await page.wait_for_timeout(2500)
                shot = out_dir / "sannysoft.png"
                await page.screenshot(path=str(shot), full_page=True)
                print(f"\n[check] sannysoft 截图: {shot}")
            except Exception as exc:  # noqa: BLE001
                print(f"\n[check] sannysoft 抓取失败: {exc}")

            print(f"\n[check] FAIL 项: {failed}")
            return 1 if failed else 0
        finally:
            await context.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="BOSS 采集环境自检")
    parser.add_argument("--pilot", action="store_true", help="使用真实采集 profile（会留下浏览痕迹）")
    args = parser.parse_args()
    profile_root, out_dir = _picked_profile(args.pilot)
    raise SystemExit(asyncio.run(_run(profile_root, out_dir)))


if __name__ == "__main__":
    main()
