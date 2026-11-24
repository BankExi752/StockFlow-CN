@echo off
REM StockFlow-CN 一键启动（双击即可）
REM 参数：start.bat -Port 9000 / start.bat -Lan / start.bat -SkipBuild
chcp 65001 >nul
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
if errorlevel 1 pause
endlocal
