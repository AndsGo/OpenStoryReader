@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m openstoryreader %*
) else (
  python -m openstoryreader %*
)
if errorlevel 1 pause
