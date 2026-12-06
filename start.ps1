# StockFlow-CN 一键启动脚本（Windows PowerShell）
# 用法：
#   .\start.ps1                 # 默认 127.0.0.1:8823
#   .\start.ps1 -Port 9000      # 指定端口
#   .\start.ps1 -Lan            # 监听 0.0.0.0（局域网可访问）
#   .\start.ps1 -SkipBuild      # 跳过前端构建（用已有 dist）
#   .\start.ps1 -Reinstall      # 强制重装 Python 依赖
#
# 日常推荐：双击「StockFlow启动.bat」——后台常驻 + 自动开浏览器 + 崩溃自愈
param(
    [int]$Port = 0,
    [switch]$Lan,
    [switch]$SkipBuild,
    [switch]$Reinstall
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

function Info($msg) { Write-Host "[StockFlow] $msg" -ForegroundColor Cyan }
function Warn($msg) { Write-Host "[StockFlow] $msg" -ForegroundColor Yellow }
function Fail($msg) { Write-Host "[StockFlow] $msg" -ForegroundColor Red; exit 1 }

# ---------- 1. Python 虚拟环境 ----------
$venvPy = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) {
    Info "未找到 .venv，正在创建虚拟环境…"
    $launcher = $null
    foreach ($cand in @("py", "python")) {
        if (Get-Command $cand -ErrorAction SilentlyContinue) { $launcher = $cand; break }
    }
    if (-not $launcher) { Fail "未找到 Python，请先安装 Python 3.10+ 并加入 PATH" }
    if ($launcher -eq "py") { & py -3.12 -m venv .venv 2>$null } else { & python -m venv .venv 2>$null }
    if (-not (Test-Path $venvPy)) {
        if ($launcher -eq "py") { & py -3 -m venv .venv } else { & python -m venv .venv }
    }
    if (-not (Test-Path $venvPy)) { Fail "虚拟环境创建失败" }
}

# ---------- 2. Python 依赖 ----------
$req = Join-Path $root "requirements.txt"
$stamp = Join-Path $root ".venv\.deps-stamp"
$needInstall = $Reinstall -or (-not (Test-Path $stamp)) -or ((Get-Item $req).LastWriteTime -gt (Get-Item $stamp).LastWriteTime)
if ($needInstall) {
    Info "安装 Python 依赖（首次约 2-5 分钟）…"
    & $venvPy -m pip install --upgrade pip -q
    & $venvPy -m pip install -r $req
    if ($LASTEXITCODE -ne 0) { Fail "Python 依赖安装失败" }
    New-Item -ItemType File -Path $stamp -Force | Out-Null
} else {
    Info "Python 依赖已是最新（跳过，-Reinstall 可强制重装）"
}

# ---------- 3. 前端构建 ----------
$distIndex = Join-Path $root "webapp\static\dist\index.html"
$frontend = Join-Path $root "frontend"
if (-not $SkipBuild) {
    if (-not (Test-Path $distIndex)) {
        if (Test-Path (Join-Path $frontend "package.json")) {
            if (Get-Command npm -ErrorAction SilentlyContinue) {
                Info "构建前端（首次约 1-3 分钟）…"
                Push-Location $frontend
                if (-not (Test-Path "node_modules")) { & npm install --no-audit --no-fund }
                & npm run build
                $code = $LASTEXITCODE
                Pop-Location
                if ($code -ne 0) { Warn "前端构建失败，继续使用旧版单页界面" }
            } else {
                Warn "未找到 npm，跳过前端构建（将使用旧版单页界面）"
            }
        }
    } else {
        Info "前端构建产物已存在（跳过，-SkipBuild / 删除 webapp\static\dist 可重建）"
    }
}

# ---------- 4. 环境文件 ----------
if (-not (Test-Path (Join-Path $root ".env")) -and (Test-Path (Join-Path $root ".env.example"))) {
    Warn "未找到 .env（Web 界面可在页面里填 key，CLI 需要 .env）"
}

# ---------- 5. 启动 ----------
# 控制台统一 UTF-8：否则 Python 的中文日志在 GBK 控制台里是乱码
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}
if ($Port -le 0) {
    if ($env:STOCKFLOW_PORT) { $Port = [int]$env:STOCKFLOW_PORT } else { $Port = 8823 }
}
$bind = if ($Lan) { "0.0.0.0" } else { "127.0.0.1" }

# 端口占用检查
$busy = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($busy) { Fail "端口 $Port 已被占用（PID $($busy.OwningProcess)），请换个端口：.\start.ps1 -Port 8824" }

$shown = if ($Lan) { "http://<本机IP>:$Port" } else { "http://127.0.0.1:$Port" }
Info "启动中… 稍后浏览器打开 $shown"
Info "（数据存在 data\stockflow.db，重启不丢；Ctrl+C 停止）"
& $venvPy -m uvicorn webapp.main:web --host $bind --port $Port
