@echo off
REM Wash-E Backend Startup Script for Windows

echo Starting Wash-E Backend Server...
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo Python is not installed. Please install Python 3.8 or higher.
    pause
    exit /b 1
)

echo Python found:
python --version

REM Check if virtual environment exists
if not exist "venv\" (
    echo Creating virtual environment...
    python -m venv venv
    echo Virtual environment created
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat

REM Install/update dependencies
echo Installing dependencies...
pip install -r requirements.txt --quiet

REM Check if .env file exists
if not exist ".env" (
    echo WARNING: No .env file found. Using default configuration...
    echo You can create a .env file from .env.example for custom configuration
)

echo.
echo Starting Flask server...
echo ================================================
echo.

REM Run the Flask app
python app.py

pause
