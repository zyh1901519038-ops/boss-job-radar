#!/bin/bash
set -e
cd "$(dirname "$0")"
# 首次双击若提示无执行权限，请在终端运行 chmod +x "启动工具_Mac.command"。
if ! command -v python3 >/dev/null || ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
    echo "请先安装 Python 3.11 或以上版本。"
    exit 1
fi
[[ -x .venv/bin/python ]] || python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-local.txt
.venv/bin/python -m playwright install chromium
export PUBLIC_DEMO_MODE=false
(
    for ((attempt = 0; attempt < 30; attempt++)); do
        if curl --fail --silent --max-time 1 http://127.0.0.1:8000/health >/dev/null; then
            open http://127.0.0.1:8000
            break
        fi
        sleep 1
    done
) &
exec .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
