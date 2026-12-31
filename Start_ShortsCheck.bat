@echo off
cd /d "%~dp0"
python --version >nul 2>nul
if errorlevel 1 (
  py -3 -m shortscheck --gui
) else (
  python -m shortscheck --gui
)
if errorlevel 1 pause
