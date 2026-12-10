"""手动触发一次登录态自检。

与周检逻辑完全一致（先复用会话缓存，失败才刷会话），用于排障：
    .venv\\Scripts\\python tools\\check_session.py

退出码：0 有效，1 失效，2 结论未知（网络异常等）。
"""

from __future__ import annotations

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

from backend.session_health import probe_session
from backend.storage import Storage

PROFILE = ROOT / "data" / "browser_profile"
DB = ROOT / "data" / "radar.db"


async def _run() -> int:
    tmp = ROOT / "data" / ".tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ["TEMP"] = str(tmp)
    os.environ["TMP"] = str(tmp)

    check = await probe_session(PROFILE, allow_refresh=True)
    print(f"[session] {check.checked_at}  阶段={check.stage}  有效={check.ok}")
    if check.code is not None:
        print(f"[session] 业务码={check.code}")
    print(f"[session] {check.message}")

    if DB.exists():
        store = Storage(DB)
        store.initialize()
        store.save_session_check(check)
        print("[session] 已写入告警状态，刷新看板即可看到。")

    if check.stage == "skipped":
        return 2
    return 0 if check.ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_run()))
