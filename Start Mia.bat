@echo off
setlocal
cd /d "%~dp0"
title Start Mia

if not exist ".venv\Scripts\python.exe" (
  echo Mia is not installed yet. Run "Install Mia.bat" first.
  pause
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\windows\start_mia.ps1"
if errorlevel 1 pause
