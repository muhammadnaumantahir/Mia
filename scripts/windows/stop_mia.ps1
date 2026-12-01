$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$pidFile = Join-Path $root ".mia.pid"

if (-not (Test-Path $pidFile)) {
    Write-Host "No Mia instance started by Start Mia.bat is currently tracked."
    exit 0
}

try {
    $targetPid = [int](Get-Content $pidFile -Raw).Trim()
} catch {
    Write-Host "Mia's process record is invalid. Remove .mia.pid only after checking Task Manager." -ForegroundColor Yellow
    exit 1
}

$target = Get-CimInstance Win32_Process -Filter "ProcessId = $targetPid"
if ($null -eq $target) {
    Remove-Item $pidFile -Force
    Write-Host "Mia was already stopped."
    exit 0
}

if ($target.CommandLine -notmatch '(-m\s+mia|mia\.observatory\.api)') {
    Write-Host "The recorded process is not recognizably Mia; refusing to stop an unrelated process." -ForegroundColor Red
    exit 1
}

Stop-Process -Id $targetPid -Force
$stopped = $false
for ($attempt = 0; $attempt -lt 10; $attempt++) {
    Start-Sleep -Milliseconds 300
    if (-not (Get-Process -Id $targetPid -ErrorAction SilentlyContinue)) {
        $stopped = $true
        break
    }
}
if (-not $stopped) {
    Write-Host "Windows has not confirmed that Mia stopped. Keep the process record for another attempt." -ForegroundColor Red
    exit 1
}
Remove-Item $pidFile -Force
Write-Host "Mia has been stopped."
