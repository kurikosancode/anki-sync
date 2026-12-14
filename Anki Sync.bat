@echo off
setlocal

rem Change this to the folder where you saved main.py
set "SCRIPT_DIR=C:\Users\Admiin\Documents\projects\anki_sync"
set "SCRIPT_FILE=%SCRIPT_DIR%\main.py"

if not exist "%SCRIPT_FILE%" (
    echo [ERROR] Could not find script: "%SCRIPT_FILE%"
    pause
    exit /b 1
)

rem Prefer pythonw so no extra black command window stays open behind the GUI
where pythonw >nul 2>&1
if %errorlevel% equ 0 (
    start "" pythonw "%SCRIPT_FILE%"
    exit /b 0
)

where python >nul 2>&1
if %errorlevel% equ 0 (
    start "" python "%SCRIPT_FILE%"
    exit /b 0
)

where py >nul 2>&1
if %errorlevel% equ 0 (
    start "" py -3 "%SCRIPT_FILE%"
    exit /b 0
)

echo [ERROR] Python was not found in PATH or via the py launcher.
pause
exit /b 1