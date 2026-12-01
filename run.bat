@echo off
title Rosetta Spanish Practice Assistant
cd /d "%~dp0"
python app.py
if errorlevel 1 (
  echo.
  echo The app could not start. Make sure Python 3.10+ is installed and added to PATH.
  pause
)
