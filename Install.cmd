@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0" || exit /b 1
python -I -X utf8 -u updater\update.py install
set "rc=%errorlevel%"
pause
exit /b %rc%
