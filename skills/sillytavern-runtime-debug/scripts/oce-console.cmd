@echo off
setlocal
cd /d "%~dp0"
where node >nul 2>nul
if errorlevel 1 (
  echo Node.js was not found in PATH.
  pause
  exit /b 1
)
if /i "%~1"=="--no-open" (
  node "%~dp0oce-console.mjs" --no-open
  exit /b
)
start "TavernWeave OCE" /min node "%~dp0oce-console.mjs"
if errorlevel 1 pause
