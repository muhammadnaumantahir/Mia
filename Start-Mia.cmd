@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto install
if not exist "frontend\node_modules\.bin\vite.cmd" goto install
if /i "%~1"=="web" (
  ".venv\Scripts\ultron.exe" gui
  exit /b
)
start "" ".venv\Scripts\pythonw.exe" -m ultron.ultron_desktop --open
exit /b
:install
echo Complete the Python and frontend setup in README.md first.
pause
exit /b 1
