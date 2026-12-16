@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
for %%F in (vcruntime140.dll vcruntime140_1.dll msvcp140.dll) do (
    if not exist "%SystemRoot%\System32\%%F" (
        echo Missing %%F. Install Microsoft Visual C++ v14 Redistributable x64, then try again.
        echo https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist
        if exist "ReadSamples.html" start "" "%~dp0ReadSamples.html"
        pause
        exit /b 2
    )
)
".\OpenStoryReader.exe" %*
if errorlevel 1 (
    echo Startup failed. Check the x64 runtime and extract the entire ZIP again.
    pause
    exit /b 1
)
