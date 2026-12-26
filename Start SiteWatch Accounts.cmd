@echo off
setlocal
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" (
  echo Run Setup SiteWatch.cmd first.
  pause
  exit /b 1
)
echo Starting SiteWatch with Supabase Auth and billable AI analysis.
"backend\.venv\Scripts\python.exe" run_demo.py --mode accounts
if errorlevel 1 pause
