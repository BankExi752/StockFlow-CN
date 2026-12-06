# StockFlow-CN 守护进程（独立运行，不依赖终端窗口）
#
# 职责：
#   1. 启动 uvicorn（webapp.main:web），进程退出后 5 秒自动重启；
#   2. 同一时间只允许一个守护进程（互斥），避免重复拉起；
#   3. 启动成功后自动打开浏览器（-OpenBrowser 由启动器传入）。
#
# 日志：logs\uvicorn.out.log / logs\uvicorn.err.log / logs\serve.log
# 停止：运行 Stop-StockFlow.cmd，或 .\StockFlow-OneClick.ps1 -Stop
param(
    [int]$Port = 0,
    [switch]$OpenBrowser
)

$ErrorActionPreference = "Continue"
$host.UI.RawUI.WindowTitle = "StockFlow-CN 守护进程（关闭此窗口 = 停止服务）"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

# ---------- 单实例互斥：第二个守护进程直接退出 ----------
$mutex = New-Object System.Threading.Mutex($false, "Local\StockFlowCN_Daemon")
try {
    if (-not $mutex.WaitOne(0)) {
        Write-Host "[StockFlow] 守护进程已在运行，本次无需重复启动" -ForegroundColor Yellow
        Start-Sleep -Seconds 2
        exit 0
    }
} catch {
    # 互斥量创建失败（极少见）时不阻塞，继续往下跑
}

$logDir = Join-Path $root "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$outLog = Join-Path $logDir "uvicorn.out.log"
$errLog = Join-Path $logDir "uvicorn.err.log"
$serveLog = Join-Path $logDir "serve.log"

function Log($msg) {
    "[$(Get-Date -Format s)] $msg" | Out-File -Append -Encoding utf8 $serveLog
}

# ---------- Python 环境：不存在就先建 venv + 装依赖 ----------
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "[StockFlow] 首次运行：正在创建虚拟环境并安装依赖（约 2-5 分钟，请勿关闭本窗口）…" -ForegroundColor Cyan
    $launcher = $null
    foreach ($cand in @("py", "python")) {
        if (Get-Command $cand -ErrorAction SilentlyContinue) { $launcher = $cand; break }
    }
    if (-not $launcher) {
        Write-Host "[StockFlow] 未找到 Python，请先安装 Python 3.10-3.12 并勾选 Add to PATH" -ForegroundColor Red
        Read-Host "按回车退出"; exit 1
    }
    if ($launcher -eq "py") { & py -3.12 -m venv .venv 2>$null; if (-not (Test-Path $py)) { & py -3 -m venv .venv } }
    else { & python -m venv .venv }
    if (-not (Test-Path $py)) {
        Write-Host "[StockFlow] 虚拟环境创建失败，请检查 Python 安装" -ForegroundColor Red
        Read-Host "按回车退出"; exit 1
    }
    & $py -m pip install -q --upgrade pip 2>$null
    & $py -m pip install -r (Join-Path $root "requirements.txt")
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[StockFlow] 依赖安装失败（检查网络后重试）" -ForegroundColor Red
        Read-Host "按回车退出"; exit 1
    }
}

# 依赖是否装全：缺了关键包就补装一次（例如换了电脑直接拷贝了项目目录）
$probe = & $py -c "import fastapi, uvicorn, langgraph, langchain_openai, akshare, pandas; print('ok')" 2>$null
if ($probe -ne "ok") {
    Write-Host "[StockFlow] 检测到依赖不完整，正在补装（约 1-3 分钟）…" -ForegroundColor Cyan
    & $py -m pip install -r (Join-Path $root "requirements.txt")
}

$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
if ($Port -le 0) {
    $Port = if ($env:STOCKFLOW_PORT) { [int]$env:STOCKFLOW_PORT } else { 8823 }
}
$url = "http://127.0.0.1:$Port"

# ---------- 已在本端口运行的服务：直接打开浏览器 ----------
$listening = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($listening) {
    Log "端口 $Port 已在监听，直接打开浏览器"
    Write-Host "[StockFlow] 服务已在运行：$url" -ForegroundColor Green
    if ($OpenBrowser) { Start-Process $url }
    Start-Sleep -Seconds 2
    exit 0
}

# 清屏并显示状态：这个窗口就是运行状态指示，关掉即停止服务
Clear-Host
Write-Host "==============================================" -ForegroundColor DarkCyan
Write-Host "  StockFlow-CN 已启动：$url" -ForegroundColor Green
Write-Host "  浏览器会自动打开；本窗口保持开启即为运行中" -ForegroundColor Gray
Write-Host "  关闭本窗口 = 停止服务（下次双击启动器即可）" -ForegroundColor Gray
Write-Host "==============================================" -ForegroundColor DarkCyan
Write-Host ""

$opened = $false
while ($true) {
    Log "uvicorn 启动（端口 $Port）"
    $proc = Start-Process -FilePath $py `
        -ArgumentList @("-m", "uvicorn", "webapp.main:web", "--host", "127.0.0.1", "--port", "$Port") `
        -WorkingDirectory $root -NoNewWindow -PassThru `
        -RedirectStandardOutput $outLog -RedirectStandardError $errLog

    # 等端口就绪（最多 60 秒）再打开浏览器：首次启动要建库/加载路由
    if ($OpenBrowser -and -not $opened) {
        $deadline = (Get-Date).AddSeconds(60)
        while ((Get-Date) -lt $deadline) {
            if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
                Start-Process $url; $opened = $true; break
            }
            if ($proc.HasExited) { break }
            Start-Sleep -Milliseconds 500
        }
    }

    $proc.WaitForExit()
    Log "uvicorn 退出（code=$($proc.ExitCode)），5 秒后重启"
    Write-Host "[StockFlow] 服务异常退出，5 秒后自动重启…" -ForegroundColor Yellow
    Start-Sleep -Seconds 5
}
