@echo off
setlocal
cd /d "%~dp0"
if not exist "sitewatch\dist-public-demo\index.html" (
  echo Build the public demo first: cd sitewatch ^& npm.cmd run build:public-demo
  pause
  exit /b 1
)
echo SiteWatch fictional replay: http://127.0.0.1:5182/
echo Keep this window open. Press Ctrl+C to stop.
python -m http.server 5182 --bind 127.0.0.1 --directory "sitewatch\dist-public-demo"
if errorlevel 1 pause
