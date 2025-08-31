@echo off
setlocal enableextensions enabledelayedexpansion

REM Change to script directory
pushd "%~dp0"

REM Create venv if missing
if not exist "venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    py -3 -m venv venv || goto :venv_error
)

REM Upgrade pip and install requirements
call "venv\Scripts\python.exe" -m pip install --upgrade pip
call "venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :pip_error

REM Run the app
set PYTHONIOENCODING=utf-8
"venv\Scripts\python.exe" app.py

popd
exit /b 0

:venv_error
echo.
echo Failed to create a Python virtual environment.
echo Please install Python 3.8+ from https://www.python.org/downloads/windows/
pause
exit /b 1

:pip_error
echo.
echo Failed to install required Python packages.
echo Try running this script again. If it persists, ensure your internet connection is working.
pause
exit /b 1

