@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -m scripts.setup_openai
if errorlevel 1 pause
