@echo off
chcp 65001 >nul
cd /d "%~dp0"
title A股监控服务
echo A股监控 Web 服务已启动
echo   本机访问: http://127.0.0.1:8000
echo   手机访问: http://本机局域网IP:8000
echo 关闭本窗口即停止服务。
echo.
".venv\Scripts\python.exe" -m alembic upgrade head
".venv\Scripts\python.exe" -m uvicorn backend.app:app --host 0.0.0.0 --port 8000
echo.
echo 服务已退出（可能端口被占用）。
pause
