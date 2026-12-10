@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if not errorlevel 1 (
    py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
    if not errorlevel 1 goto use_py
)
python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if errorlevel 1 (
    echo 请先安装 Python 3.11 或以上版本，并勾选添加到 PATH。
    pause
    exit /b 1
)
if not exist ".venv\Scripts\python.exe" python -m venv .venv
goto install

:use_py
if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv

:install
if not exist ".venv\Scripts\python.exe" goto failure
".venv\Scripts\python.exe" -m pip install -r requirements-local.txt || goto failure
".venv\Scripts\python.exe" -m playwright install chromium || goto failure
set PUBLIC_DEMO_MODE=false
start "" /b ".venv\Scripts\python.exe" -c "import time, urllib.request, webbrowser; exec('for _ in range(30):\n try:\n  urllib.request.urlopen(\'http://127.0.0.1:8000/health\', timeout=1).close()\n  webbrowser.open(\'http://127.0.0.1:8000\')\n  break\n except OSError:\n  time.sleep(1)')"
".venv\Scripts\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
if errorlevel 1 goto failure
exit /b 0

:failure
echo 启动失败，请查看上方提示。
pause
exit /b 1
