@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo [1/4] 检查 Python 虚拟环境...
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

echo [2/4] 检查后端依赖...
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, playwright, apscheduler, httpx" >nul 2>&1
if errorlevel 1 (
    echo 正在通过清华镜像源安装后端依赖...
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements-local.txt || goto failure
) else (
    echo 后端依赖已就绪，跳过安装。
)

echo [3/4] 检查本地浏览器与前端静态资源...
set HAS_BROWSER=0
if exist "C:\Program Files\Google\Chrome\Application\chrome.exe" set HAS_BROWSER=1
if exist "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" set HAS_BROWSER=1
if exist "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" set HAS_BROWSER=1
if exist "C:\Program Files\Microsoft\Edge\Application\msedge.exe" set HAS_BROWSER=1
if "%HAS_BROWSER%"=="1" (
    echo 已检测到本机 Chrome / Edge 浏览器，跳过 Chromium 下载。
) else (
    echo 未检测到 Chrome / Edge，正在安装 Playwright Chromium...
    ".venv\Scripts\python.exe" -m playwright install chromium || goto failure
)

if not exist "frontend\dist\index.html" (
    where npm >nul 2>&1
    if not errorlevel 1 (
        echo 首次本地运行，正在构建前端界面...
        pushd frontend
        call npm ci --registry=https://registry.npmmirror.com && call npm run build
        if errorlevel 1 (
            popd
            goto failure
        )
        popd
    ) else (
        echo 未检测到 Node.js / npm，将仅启动后端 API 服务。
    )
)

echo [4/4] 启动本地服务 http://127.0.0.1:8000 ...
set PUBLIC_DEMO_MODE=false
start "" /b ".venv\Scripts\python.exe" -c "import subprocess, time, urllib.request; exec('for _ in range(30):\n try:\n  urllib.request.urlopen(\'http://127.0.0.1:8000/health\', timeout=1).close()\n  subprocess.Popen([\'cmd\', \'/c\', \'start\', \'', \'http://127.0.0.1:8000\'])\n  print(\'\n>>> 服务已就绪，已尝试自动打开浏览器：http://127.0.0.1:8000 <<<\n\', flush=True)\n  break\n except OSError:\n  time.sleep(1)')"
".venv\Scripts\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
if errorlevel 1 goto failure
exit /b 0

:failure
echo 启动失败，请查看上方提示。
pause
exit /b 1
