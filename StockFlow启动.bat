@echo off
REM ============================================================
REM  StockFlow-CN 一键启动 —— 双击本文件即可
REM    首次运行会自动安装依赖（约 2-5 分钟），之后几秒就绪
REM    启动成功后浏览器自动打开 http://127.0.0.1:8823
REM    重复双击不会起多个实例（已在运行时只打开浏览器）
REM    停止服务：双击「StockFlow停止.bat」
REM ============================================================
chcp 65001 >nul
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0StockFlow-OneClick.ps1" %*
if errorlevel 1 (
  echo.
  echo [StockFlow] 启动过程出错，详情见 logs\uvicorn.err.log
  pause
  exit /b 1
)
ping -n 3 127.0.0.1 >nul
endlocal
