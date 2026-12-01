$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$python = Join-Path $root ".venv\Scripts\python.exe"
$pidFile = Join-Path $root ".mia.pid"
$logDir = Join-Path $root "logs"
$stdoutLog = Join-Path $logDir "mia-startup.log"
$stderrLog = Join-Path $logDir "mia-errors.log"
$url = "http://127.0.0.1:8765/assistant"
$healthUrl = "http://127.0.0.1:8765/health"

if (-not (Test-Path $python)) {
    Write-Host 'Mia is not installed. Run "Install Mia.bat" first.' -ForegroundColor Yellow
    exit 1
}

try {
    $health = Invoke-RestMethod -Uri $healthUrl -TimeoutSec 2
    if ($health.status -eq "ok" -and $health.service -eq "mia") {
        Start-Process $url
        Write-Host "Mia is already running. Opened $url"
        exit 0
    }
} catch {
    # No Mia health response; check whether another application owns the port.
}

$portOwner = Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($null -ne $portOwner) {
    Write-Host "Port 8765 is already in use by process $($portOwner.OwningProcess), but it did not identify itself as Mia." -ForegroundColor Red
    Write-Host "Close that application or configure a different MIA_PORT before starting Mia."
    exit 1
}

New-Item -ItemType Directory -Path $logDir -Force | Out-Null
Remove-Item $stdoutLog, $stderrLog -Force -ErrorAction SilentlyContinue
$process = Start-Process -FilePath $python -ArgumentList @("-m", "mia") -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdoutLog -RedirectStandardError $stderrLog
Set-Content -Path $pidFile -Value $process.Id -Encoding ascii

$ready = $false
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    Start-Sleep -Seconds 1
    $process.Refresh()
    if ($process.HasExited) {
        Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
        Write-Host "Mia stopped during startup. Recent error details:" -ForegroundColor Red
        if (Test-Path $stderrLog) { Get-Content $stderrLog -Tail 30 }
        if (Test-Path $stdoutLog) { Get-Content $stdoutLog -Tail 15 }
        exit 1
    }
    try {
        $health = Invoke-RestMethod -Uri $healthUrl -TimeoutSec 2
        if ($health.status -eq "ok" -and $health.service -eq "mia") {
            $ready = $true
            break
        }
    } catch {
        # Keep waiting for the loopback server.
    }
}

if (-not $ready) {
    Write-Host "Mia did not become ready within 30 seconds. Recent error details:" -ForegroundColor Red
    if (Test-Path $stderrLog) { Get-Content $stderrLog -Tail 30 }
    Write-Host "Use Stop Mia.bat before retrying. Logs are in the Mia logs folder."
    exit 1
}

Start-Process $url
Write-Host "Mia is ready at $url"
