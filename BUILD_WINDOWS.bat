@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    echo Python 3 is required. Install it from python.org and run this again.
    pause
    exit /b 1
)
py -3 build_bios.py
if errorlevel 1 echo STOP - image generation failed. Do not erase or write your chip.
pause
