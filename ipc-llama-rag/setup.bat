@echo off
echo ============================================
echo   Indian Legal Assistant - Setup Script
echo ============================================
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH
    echo Please install Python 3.9+ from python.org
    pause
    exit /b 1
)
echo [OK] Python found

REM Create virtual environment
if not exist "venv" (
    echo [INFO] Creating virtual environment...
    python -m venv venv
)
echo [OK] Virtual environment ready

REM Activate virtual environment
call venv\Scripts\activate.bat

REM Install dependencies
echo [INFO] Installing dependencies...
pip install -r requirements.txt

echo.
echo ============================================
echo   Setup Complete!
echo ============================================
echo.
echo Next steps:
echo 1. Make sure Ollama is installed and running
echo    - Download from: https://ollama.ai/
echo    - Run: ollama serve
echo    - Pull a model: ollama pull llama3.2
echo.
echo 2. Start the application:
echo    - Run: python main.py
echo.
echo 3. Open browser: http://localhost:8000
echo.
pause
