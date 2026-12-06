# 把 StockFlow-CN 注册为「登录自启 + 崩溃自愈」的常驻服务，并立即启动一次
# 用法：.\install-autostart.ps1            安装并启动
#       .\install-autostart.ps1 -Uninstall 取消自启并停止服务
#
# 优先用计划任务（进程归 Task Scheduler，最稳）；
# 没有注册计划任务的权限时，自动退回「启动文件夹 + WMI 拉起」——普通用户即可，不需要管理员。
param([switch]$Uninstall)

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$serve = Join-Path $root "daemon.ps1"   # 与本项目的一键启动共用同一个守护进程
$taskName = "StockFlow-CN"
$startupCmd = Join-Path ([Environment]::GetFolderPath("Startup")) "StockFlow-CN.cmd"
$port = if ($env:STOCKFLOW_PORT) { [int]$env:STOCKFLOW_PORT } else { 8823 }

function Stop-Server {
    Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -and $_.CommandLine -match 'uvicorn\s+webapp\.main:web' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Get-CimInstance Win32_Process -Filter "name='powershell.exe' or name='pwsh.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -and $_.CommandLine -match 'daemon\.ps1' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
        ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
}

if ($Uninstall) {
    Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
    if (Test-Path $startupCmd) { Remove-Item $startupCmd -Force }
    Stop-Server
    Write-Host "[StockFlow] 已取消自启并停止服务" -ForegroundColor Yellow
    exit 0
}

if (-not (Test-Path $serve)) { Write-Host "找不到 daemon.ps1: $serve" -ForegroundColor Red; exit 1 }

# ---------- 1) 尝试计划任务（需要权限） ----------
$taskOk = $false
try {
    $action = New-ScheduledTaskAction -Execute "powershell.exe" `
        -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$serve`" -Port $port" `
        -WorkingDirectory $root
    $trigger = New-ScheduledTaskTrigger -AtLogOn
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
        -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) `
        -ExecutionTimeLimit ([TimeSpan]::Zero)
    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger `
        -Settings $settings -Description "StockFlow-CN 本地 Web 服务（自动重启）" -Force -ErrorAction Stop | Out-Null
    $taskOk = $true
} catch {
    Write-Host "[StockFlow] 计划任务注册失败（权限不足），退回启动文件夹方案" -ForegroundColor Yellow
}

# ---------- 2) 兜底：启动文件夹 ----------
if (-not $taskOk) {
    $cmd = "@echo off`r`nstart `"`" powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$serve`" -Port $port`r`n"
    [System.IO.File]::WriteAllText($startupCmd, $cmd, [System.Text.Encoding]::Default)
    Write-Host "[StockFlow] 已写入启动项：$startupCmd" -ForegroundColor Green
}

# ---------- 3) 立即启动（WMI 拉起，脱离当前终端/作业，关掉窗口也不影响） ----------
if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
    Write-Host "[StockFlow] 端口 $port 已在监听，无需重复启动" -ForegroundColor Cyan
} else {
    $line = "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$serve`" -Port $port"
    try {
        $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $line }
        if ($r.ReturnValue -eq 0) {
            Write-Host "[StockFlow] 已启动（PID $($r.ProcessId)）" -ForegroundColor Green
        } else {
            Write-Host "[StockFlow] WMI 启动失败（$($r.ReturnValue)），请双击 StockFlow启动.bat" -ForegroundColor Red
        }
    } catch {
        Write-Host "[StockFlow] WMI 启动异常：$($_.Exception.Message)，请双击 StockFlow启动.bat" -ForegroundColor Red
    }
}

Write-Host ""
Write-Host "  访问：http://127.0.0.1:$port"
Write-Host "  日志：$root\logs\uvicorn.err.log（stderr）/ uvicorn.out.log / serve.log"
Write-Host "  停止/取消自启：.\install-autostart.ps1 -Uninstall"
if ($taskOk) { Write-Host "  自启方式：计划任务「$taskName」（登录时触发）" }
else { Write-Host "  自启方式：启动文件夹 StockFlow-CN.cmd（登录时触发）" }
