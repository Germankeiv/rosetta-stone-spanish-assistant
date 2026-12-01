@echo off
setlocal
title Rosetta Spanish Practice Assistant
cd /d "%~dp0"

REM Prefer the Windows Python launcher so the newest installed Python 3 is used.
set "PYTHON_CMD=python"
where py >nul 2>nul
if not errorlevel 1 set "PYTHON_CMD=py -3"

echo Checking Python version...
%PYTHON_CMD% --version
%PYTHON_CMD% -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)"
if errorlevel 1 goto old_python

echo.
echo Starting Rosetta Spanish Practice Assistant...
echo If the app crashes, the actual error will appear below.
echo.
%PYTHON_CMD% app.py
if errorlevel 1 (
  echo.
  echo The app stopped because of an error. Please take a screenshot of the error above.
)
goto finish

:old_python
echo.
echo This launcher found a Python version older than 3.10.
echo Install or select Python 3.10 or newer, then try again.

:finish
echo.
pause
