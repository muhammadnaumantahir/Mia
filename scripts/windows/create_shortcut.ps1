$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$desktop = [Environment]::GetFolderPath("Desktop")
$shortcutPath = Join-Path $desktop "Mia.lnk"
$target = Join-Path $root "Start Mia.bat"

if (-not (Test-Path $target)) {
    Write-Host "Start Mia.bat was not found; skipping desktop shortcut." -ForegroundColor Yellow
    exit 1
}

$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut($shortcutPath)
$link.TargetPath = $target
$link.WorkingDirectory = $root
$link.Description = "Start your local Mia personal AI assistant"
$link.Save()
Write-Host "Created Mia shortcut on the desktop."
