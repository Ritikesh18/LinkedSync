@echo off
echo Starting LinkedIn Automation Tool...
venv\Scripts\python main.py
if errorlevel 1 (
    echo.
    echo ERROR: Failed to start. Have you run setup.bat first?
    pause
)
