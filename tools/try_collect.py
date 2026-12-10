"""跑一次真实采集，用于验证环境是否还会被风控挑战。

用法（在项目根目录）：
    .venv\\Scripts\\python tools\\try_collect.py                 # 默认 全国 / AI 应用
    .venv\\Scripts\\python tools\\try_collect.py 成都 "Python"
    .venv\\Scripts\\python tools\\try_collect.py --reset          # 清冷却标记后重试

行为：可见窗口打开 BOSS 搜索页 → 命中验证时会打印提示并等待人工处理 →
读取前 20 条卡片并打印要点。退出码 0 表示干净通过。
"""

from __future__ import annotations

import argparse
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

from backend.collector import CollectionError, VerificationRequired, collect_live
from backend.config import CITY_CODES, NATIONWIDE_CITY_CODE, Settings
from backend.stealth import clear_cooldown, cooldown_remaining

PROFILE = ROOT / "data" / "browser_profile"


def _settings(city: str, keyword: str) -> Settings:
    code = CITY_CODES.get(city, NATIONWIDE_CITY_CODE)
    return Settings(city=city, city_code=code, keyword=keyword, max_items=20)


async def _run(settings: Settings) -> int:
    left = cooldown_remaining(PROFILE)
    if left > 0:
        print(f"[try] 冷却中，剩余 {left}s。加 --reset 可强制清除。")
        return 2

    started = time.perf_counter()
    state = {"waiting": False}

    def on_waiting(message: str) -> None:
        state["waiting"] = True
        print(f"[try] 等待人工处理：{message}")

    def on_resumed() -> None:
        state["waiting"] = False
        print("[try] 人工验证已通过，继续。")

    try:
        jobs = await collect_live(settings, PROFILE, on_waiting, on_resumed)
    except VerificationRequired as exc:
        print(f"[try] 仍被风控拦下：{exc}")
        print("[try] 下一步：换住宅出口 IP（BOSS_PROXY），或清空 data/browser_profile 后重来。")
        return 3
    except CollectionError as exc:
        print(f"[try] 采集失败：{exc}")
        return 1

    cost = time.perf_counter() - started
    print(f"\n[try] 通过风控，{cost:.1f}s 取到 {len(jobs)} 条：\n")
    for index, job in enumerate(jobs[:10], 1):
        print(f"  {index:>2}. {job.title} | {job.company} | {job.raw_salary} | {job.city}{job.district}")
    if jobs:
        print(f"\n[try] 样例链接：{jobs[0].source_url}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="单次真实采集验证")
    parser.add_argument("city", nargs="?", default="全国")
    parser.add_argument("keyword", nargs="?", default="AI 应用")
    parser.add_argument("--reset", action="store_true", help="清除风控冷却标记")
    args = parser.parse_args()

    if args.reset:
        clear_cooldown(PROFILE)
        print("[try] 冷却标记已清除。")

    raise SystemExit(asyncio.run(_run(_settings(args.city, args.keyword))))


if __name__ == "__main__":
    main()
