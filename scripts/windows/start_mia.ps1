$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$python = Join-Path $root ".venv\Scripts\python.exe"
$pidFile = Join-Path $root ".mia.pid"
$url = "http://127.0.0.1:8765/assistant"

if (-not (Test-Path $python)) {
    Write-Host 'Mia is not installed. Run "Install Mia.bat" first.' -ForegroundColor Yellow
    exit 1
}

try {
    $existing = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 2
    if ($existing.StatusCode -ge 200 -and $existing.StatusCode -lt 500) {
        Start-Process $url
        Write-Host "Mia is already running. Opened $url"
        exit 0
    }
} catch {
    # No local Mia server responded; start the owner-local instance below.
}

$process = Start-Process -FilePath $python -ArgumentList @("-m", "mia") -WorkingDirectory $root -WindowStyle Minimized -PassThru
Set-Content -Path $pidFile -Value $process.Id -Encoding ascii

$ready = $false
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    Start-Sleep -Seconds 1
    if ($process.HasExited) {
        Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
        Write-Host "Mia stopped during startup. Run the installer again or inspect the startup error." -ForegroundColor Red
        exit 1
    }
    try {
        $response = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 2
        if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 500) {
            $ready = $true
            break
        }
    } catch {
        # Keep waiting for the loopback server.
    }
}

if (-not $ready) {
    Write-Host "Mia did not become ready within 30 seconds. Use Stop Mia.bat before retrying." -ForegroundColor Red
    exit 1
}

Start-Process $url
Write-Host "Mia is ready at $url"
