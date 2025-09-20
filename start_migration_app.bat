@echo off
echo ================================
echo Database Migration Tool
echo ================================
echo.

echo Checking Python installation...
python --version
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8 or higher
    pause
    exit
)

echo.
echo Checking if required packages are installed...
python -c "import streamlit" 2>nul
if errorlevel 1 (
    echo Installing required packages...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo ERROR: Failed to install packages
        echo Please run: pip install -r requirements.txt
        pause
        exit
    )
)

echo.
echo Starting Database Migration Tool...
echo The application will open in your default web browser
echo Press Ctrl+C to stop the application
echo.

streamlit run app.py

pause 