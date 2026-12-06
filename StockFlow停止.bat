@echo off
REM ============================================================
REM  StockFlow-CN 停止服务（守护进程 + 服务进程一起停）
REM ============================================================
chcp 65001 >nul
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0StockFlow-OneClick.ps1" -Stop
pause
endlocal
