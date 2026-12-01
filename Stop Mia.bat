@echo off
setlocal
cd /d "%~dp0"
title Stop Mia

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\windows\stop_mia.ps1"
if errorlevel 1 pause
