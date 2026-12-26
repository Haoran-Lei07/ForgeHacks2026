@echo off
setlocal
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" (
  echo Run Setup SiteWatch.cmd first.
  pause
  exit /b 1
)
echo Live public catalog with local test accounts. Model usage is billable.
"backend\.venv\Scripts\python.exe" run_demo.py --mode public
if errorlevel 1 pause
