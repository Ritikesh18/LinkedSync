@echo off
echo ============================================
echo  LinkedIn Automation Tool - Setup
echo ============================================
echo.

echo [1/3] Creating virtual environment...
python -m venv venv
if errorlevel 1 (
    echo ERROR: Python not found. Please install Python 3.10+ from python.org
    pause
    exit /b 1
)

echo [2/3] Installing dependencies...
venv\Scripts\pip install playwright==1.42.0
if errorlevel 1 (
    echo ERROR: Failed to install dependencies.
    pause
    exit /b 1
)

echo [3/3] Installing Chromium browser...
venv\Scripts\playwright install chromium
if errorlevel 1 (
    echo ERROR: Failed to install Chromium.
    pause
    exit /b 1
)

echo.
echo ============================================
echo  Setup complete! Run run.bat to start.
echo ============================================
pause
