@echo off
setlocal
cd /d "%~dp0backend"
call "Setup Demo.cmd" --team
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r ..\risk-agent\requirements.txt || goto failed
cd ..\sitewatch
call npm.cmd ci --ignore-scripts --no-audit --no-fund || goto failed
call npm.cmd run build || goto failed
echo Ready. Use Start SiteWatch.cmd or Start AI Demo.cmd.
pause
exit /b 0
:failed
echo Setup failed. Review the first error above.
pause
exit /b 1
