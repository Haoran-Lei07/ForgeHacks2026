@echo off
setlocal
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" (
  echo Run Setup SiteWatch.cmd first.
  pause
  exit /b 1
)
"backend\.venv\Scripts\python.exe" run_demo.py --mode mock
if errorlevel 1 pause
