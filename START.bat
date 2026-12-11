@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ==========================================
echo   A股监控 Web - Stock Monitor
echo ==========================================

if not exist ".venv\Scripts\python.exe" (
  echo [1/3] 创建 Python 虚拟环境并安装依赖...
  python -m venv .venv 2>nul
  if errorlevel 1 goto :err
  ".venv\Scripts\python.exe" -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
  if errorlevel 1 goto :err
) else (
  echo [1/3] Python 虚拟环境已存在
  ".venv\Scripts\python.exe" -c "import fastapi, uvicorn, requests, sqlalchemy, alembic, pwdlib" >nul 2>nul
  if errorlevel 1 (
    echo       检测到依赖缺失，补装 requirements.txt...
    ".venv\Scripts\python.exe" -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
    if errorlevel 1 goto :err
  )
)

if not exist "frontend\dist\index.html" (
  echo [2/3] 构建前端（首次需要 Node.js）...
  pushd frontend
  call npm install --no-audit --no-fund
  if errorlevel 1 (popd & goto :err)
  call npm run build
  if errorlevel 1 (popd & goto :err)
  popd
) else (
  echo [2/3] 前端构建已存在
)

echo [3/3] 启动 Web 服务...
start "A股监控服务" /min cmd /c ""%~dp0run_server.bat""
timeout /t 2 /nobreak >nul
start "" http://127.0.0.1:8000

echo.
echo 已启动：http://127.0.0.1:8000
echo 关闭“A股监控服务”窗口即可停止服务。
echo.
exit /b 0

:err
echo.
echo 启动失败：请确认已安装 Python 3.10+，首次构建前端还需要 Node.js 18+。
pause
exit /b 1
