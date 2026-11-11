@echo off
setlocal
echo ============================================================
echo   Antigravity AI Desktop Agent - 1-Click Runner
echo ============================================================

set "EXE_PATH=%~dp0dist\AntigravityDesktopAgent\AntigravityDesktopAgent.exe"

if exist "%EXE_PATH%" (
    echo Starting standalone executable...
    start "" "%EXE_PATH%"
    exit /b 0
)

echo Standalone executable not found, attempting to run from Python...
python "%~dp0main.py"
if %ERRORLEVEL% neq 0 (
    echo Python launch failed. Ensure dependencies are installed via install.bat.
    pause
)
exit /b %ERRORLEVEL%

