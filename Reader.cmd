@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0" || exit /b 1
"%LOCALAPPDATA%\OpenStoryReader\runtime\venv\Scripts\python.exe" -I -X utf8 -u updater\start.py
set "rc=%errorlevel%"
if errorlevel 1 pause
exit /b %rc%
