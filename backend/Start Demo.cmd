@echo off
setlocal
set FORGE_ENGINE=mock
echo Mock mode. No model requests.
cd /d "%~dp0"
echo Open http://127.0.0.1:8000/ once the server is running. Keep this window open.
".venv\Scripts\python.exe" demo.py
if errorlevel 1 pause
