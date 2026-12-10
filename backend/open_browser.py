"""Wait for local server readiness and open the default web browser."""

from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
import webbrowser

URL = "http://127.0.0.1:8000"
HEALTH_URL = f"{URL}/health"


def open_url(url: str) -> None:
    if sys.platform == "win32":
        # Hand off to the interactive Windows Explorer shell so it respects
        # any user's default browser without hardcoding browser paths.
        try:
            subprocess.Popen(["explorer.exe", url])
            return
        except OSError:
            pass
        try:
            os.startfile(url)  # type: ignore[attr-defined]
            return
        except OSError:
            pass
    webbrowser.open(url)


def main() -> None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(40):
        try:
            with opener.open(HEALTH_URL, timeout=1):
                pass
            print(
                "\n============================================================\n"
                f">>> 服务已就绪，正在尝试自动打开浏览器：{URL}\n"
                ">>> 若浏览器未自动弹出，请直接按住 Ctrl 点击或复制上方地址打开\n"
                "============================================================\n",
                flush=True,
            )
            open_url(URL)
            return
        except OSError:
            time.sleep(0.5)


if __name__ == "__main__":
    main()
