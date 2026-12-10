"""Wait for local server readiness and open the default web browser."""

from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

URL = "http://127.0.0.1:8000"
HEALTH_URL = f"{URL}/health"

WINDOWS_BROWSERS = (
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
)


def open_url(url: str) -> None:
    if sys.platform == "win32":
        for exe in WINDOWS_BROWSERS:
            if exe.exists():
                try:
                    subprocess.Popen([str(exe), url])
                    return
                except OSError:
                    continue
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
            print(f"\n>>> 服务已就绪，正在自动打开浏览器：{URL} <<<\n", flush=True)
            open_url(URL)
            return
        except OSError:
            time.sleep(0.5)


if __name__ == "__main__":
    main()
