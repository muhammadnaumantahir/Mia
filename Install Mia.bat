@echo off
setlocal
cd /d "%~dp0"
title Install Mia

echo.
echo  MIA - Windows Setup
echo  ------------------
echo.

where py >nul 2>nul
if errorlevel 1 (
  echo Python Launcher was not found.
  echo Install Python 3.14.10 from https://www.python.org/downloads/
  echo During setup, enable the Python Launcher option.
  pause
  exit /b 1
)

py -3.14 -c "import sys; raise SystemExit(0 if sys.version_info[:3] == (3,14,10) else 1)" >nul 2>nul
if errorlevel 1 (
  echo Python 3.14.10 is required for this Mia setup.
  echo Install Python 3.14.10, then run this installer again.
  py -3.14 --version
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Creating Mia's private Python environment...
  py -3.14 -m venv .venv
  if errorlevel 1 goto :failed
)

echo Installing Mia and its core local-first services...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" -m pip install -e ".[gateway,credentials,monitoring]"
if errorlevel 1 goto :failed

echo Adding Mia's female neural voice (optional)...
".venv\Scripts\python.exe" -m pip install "edge-tts>=7,<8"
if errorlevel 1 echo Neural voice could not be installed. Mia will use a local voice instead.

if not exist ".env" if exist ".env.example" copy ".env.example" ".env" >nul
if not exist "config\applications.json" if exist "config\applications.example.json" copy "config\applications.example.json" "config\applications.json" >nul

echo Checking Mia's application startup imports...
".venv\Scripts\python.exe" -c "import uvicorn; from mia.observatory.api import app; print('Mia application imports successfully.')"
if errorlevel 1 goto :failed

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\windows\create_shortcut.ps1"
if errorlevel 1 echo Desktop shortcut could not be created. You can still use Start Mia.bat.

echo.
echo Mia setup completed.
echo Double-click "Start Mia.bat" whenever you want to use Mia.
echo.
pause
exit /b 0

:failed
echo.
echo Mia setup did not complete. The error above explains the failed step.
echo Your project files have not been deleted. Fix the reported issue and run this installer again.
pause
exit /b 1
