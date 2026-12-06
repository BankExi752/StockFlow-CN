# StockFlow-CN 一键启动 / 停止（双击「StockFlow启动.bat」调用本脚本）
#
#   StockFlow-OneClick.ps1            启动服务并自动打开浏览器（已在运行则只打开浏览器）
#   StockFlow-OneClick.ps1 -Stop      停止服务（含守护进程）
#   StockFlow-OneClick.ps1 -Port 9000 换端口
#
# 与旧 start.ps1 的区别：
#   - 不要求终端窗口一直开着：服务由隐藏的守护进程托管，崩溃 5 秒自动重启
#   - 自动打开浏览器，首次运行自动建环境/装依赖/建库
#   - 幂等：重复双击不会起多个实例
param(
    [int]$Port = 0,
    [switch]$Stop,
    [switch]$Restart
)

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

$daemon = Join-Path $root "daemon.ps1"
$port = if ($Port -gt 0) { $Port } elseif ($env:STOCKFLOW_PORT) { [int]$env:STOCKFLOW_PORT } else { 8823 }
$url = "http://127.0.0.1:$Port"
$mutexName = "Local\StockFlowCN_Daemon"

function Test-Listening([int]$p) {
    return [bool](Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue)
}

function Stop-StockFlow {
    # 1) 杀本项目拉起的所有 Python 服务进程（相对路径相对守护进程的工作目录，
    #    所以命令行里是 "uvicorn webapp.main:web"；本脚本/wmic 自身命令行不含该片段）
    Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -and $_.CommandLine -match 'uvicorn\s+webapp\.main:web' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    # 2) 杀守护进程（按脚本名匹配）
    Get-CimInstance Win32_Process -Filter "name='powershell.exe' or name='pwsh.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -and $_.CommandLine -match 'daemon\.ps1' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    # 3) 兜底：仍占着端口的进程
    Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
        ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Milliseconds 800
}

if ($Stop -or $Restart) {
    Stop-StockFlow
    Write-Host "[StockFlow] 服务已停止" -ForegroundColor Yellow
    if ($Stop) { Start-Sleep -Seconds 1; exit 0 }
}

# ---------- 已在运行：只打开浏览器 ----------
if (Test-Listening $port) {
    Write-Host "[StockFlow] 服务已在运行，正在打开浏览器：$url" -ForegroundColor Green
    Start-Process $url
    Start-Sleep -Seconds 1
    exit 0
}

# ---------- 启动隐藏守护进程（脱离本终端，关掉这个窗口也不影响） ----------
$argList = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$daemon`"", "-OpenBrowser", "-Port", "$port")
try {
    $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
        CommandLine = "powershell.exe $($argList -join ' ')"
    }
    if ($r.ReturnValue -ne 0) { throw "WMI ReturnValue=$($r.ReturnValue)" }
    Write-Host "[StockFlow] 正在启动…（首次运行需要 1-5 分钟建环境，稍后浏览器会自动打开）" -ForegroundColor Cyan
    Write-Host "[StockFlow] 地址：$url" -ForegroundColor Green
    Write-Host "[StockFlow] 若 1 分钟后仍打不开，请看 logs\uvicorn.err.log 或运行 StockFlow启动.bat 查看提示" -ForegroundColor Gray
} catch {
    # WMI 不可用（少见）→ 回退为可见窗口的守护进程
    Write-Host "[StockFlow] 后台启动不可用（$($_.Exception.Message)），改用可见窗口启动" -ForegroundColor Yellow
    Start-Process powershell.exe -ArgumentList $argList
}
Start-Sleep -Seconds 2
exit 0
