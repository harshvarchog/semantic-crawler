@echo off
echo ==============================================
echo  Semantic Web Crawler - Windows Setup Script
echo ==============================================

REM Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH. Please install Python 3.10+
    pause
    exit /b 1
)

REM Check if venv already exists
if not exist venv (
    echo [INFO] Creating Python virtual environment...
    python -m venv venv
) else (
    echo [INFO] Virtual environment already exists.
)

REM Activate virtual environment and install packages
echo [INFO] Activating virtual environment...
call venv\Scripts\activate.bat

echo [INFO] Upgrading pip...
python -m pip install --upgrade pip

echo [INFO] Installing dependencies from requirements.txt...
pip install -r requirements.txt

echo [INFO] Installing Playwright Chromium browser...
playwright install chromium

if not exist .env (
    echo [INFO] Creating .env from template...
    copy .env.example .env >nul
    echo [WARNING] Created .env file. Please edit it to add your ANTHROPIC_API_KEY and DATABASE_URL.
)

echo ==============================================
echo  Setup complete!
echo  Please configure your database and .env file.
echo ==============================================
pause
