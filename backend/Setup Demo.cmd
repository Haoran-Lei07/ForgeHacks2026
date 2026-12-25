@echo off
setlocal
cd /d "%~dp0"
echo ForgeHacks local demo setup for Windows x64
echo Requires Python 3.13 and Node.js 24 with npm. No API keys required.
where python >nul 2>&1 || goto :missing
where npm.cmd >nul 2>&1 || goto :missing
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || goto :failed
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :failed
call npm.cmd ci --ignore-scripts --no-audit --no-fund || goto :failed
call npm.cmd install --prefix .tools --ignore-scripts --no-audit --no-fund @embedded-postgres/windows-x64@17.12.0-beta.19 || goto :failed
call npm.cmd run build || goto :failed
if "%~1"=="--team" exit /b 0
echo Setup complete. Run Start Demo.cmd to launch the demo.
pause
exit /b 0

:missing
echo Python or npm was not found on PATH. See README.md for manual installation.
:failed
echo Setup did not finish. Check the first error above.
pause
exit /b 1
