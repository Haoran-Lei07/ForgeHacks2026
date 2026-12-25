@echo off
setlocal
cd /d "%~dp0backend"
if exist ".venv\Scripts\python.exe" (
 ".venv\Scripts\python.exe" -m scripts.setup_openai --risk
) else (
 python -m scripts.setup_openai --risk
)
if errorlevel 1 pause
