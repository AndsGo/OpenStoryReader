@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
set "shelf="
set /p "shelf=Library folder containing books: "
if not defined shelf exit /b 1
setlocal EnableDelayedExpansion
".\OpenStoryReader.exe" --share --port 8767 --root "!shelf!"
pause
