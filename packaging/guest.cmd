@echo off
setlocal
cd /d "%~dp0"
set /p expected=<expected.txt
echo Expected SHA256: %expected%
certutil -hashfile reader.zip SHA256 | findstr /i /x "%expected%" >nul
if errorlevel 1 (
    echo ZIP verification failed. Do not launch.
    exit /b 1
)
echo SHA256 verified.
where python.exe ffmpeg.exe ffprobe.exe
for %%F in (vcruntime140.dll vcruntime140_1.dll msvcp140.dll) do (
    if exist "%SystemRoot%\System32\%%F" (echo Present: %%F) else (echo Missing: %%F)
)
pause
set "PATH=%SystemRoot%\System32"
set "work=%TEMP%\Reader-%RANDOM%-%RANDOM%"
mkdir "%work%" || exit /b 1
tar -xf reader.zip -C "%work%" || exit /b 1
cd /d "%work%\OpenStoryReader" || exit /b 1
echo Check three books. Listen and verify turns 1-2-3, then manual page 4.
call StartReader.cmd --root "_internal\openstoryreader\examples"
echo Exit code: %errorlevel%
pause
