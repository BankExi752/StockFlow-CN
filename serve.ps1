# StockFlow-CN 常驻服务（由「计划任务」或手动启动；进程独立于任何终端）
# 自愈：uvicorn 异常退出后 5 秒自动重启；日志追加到 logs/server.log
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$logDir = Join-Path $root "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$logFile = Join-Path $logDir "server.log"

$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    "[$(Get-Date -Format s)] 找不到 .venv，请先运行 start.ps1" | Out-File -Append -Encoding utf8 $logFile
    exit 1
}

$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
$port = if ($env:STOCKFLOW_PORT) { [int]$env:STOCKFLOW_PORT } else { 8823 }

# 已有实例在监听 → 直接退出（避免计划任务重复拉起）
if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
    "[$(Get-Date -Format s)] 端口 $port 已在监听，跳过启动" | Out-File -Append -Encoding utf8 $logFile
    exit 0
}

"[$(Get-Date -Format s)] 启动 StockFlow-CN（端口 $port，日志 $logFile）" | Out-File -Append -Encoding utf8 $logFile

while ($true) {
    & $py -m uvicorn webapp.main:web --host 127.0.0.1 --port $port *>> $logFile
    "[$(Get-Date -Format s)] uvicorn 退出（code=$LASTEXITCODE），5 秒后重启" | Out-File -Append -Encoding utf8 $logFile
    Start-Sleep -Seconds 5
}
