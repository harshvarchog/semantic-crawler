#!/bin/bash
# Exit immediately if a command exits with a non-zero status
set -e

echo "=============================================="
echo "  Semantic Web Crawler - Unix Setup Script"
echo "=============================================="

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "[ERROR] Python 3 is not installed. Please install Python 3.10+"
    exit 1
fi

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "[INFO] Creating Python virtual environment..."
    python3 -m venv venv
else
    echo "[INFO] Virtual environment already exists."
fi

# Activate virtual environment
echo "[INFO] Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "[INFO] Upgrading pip..."
pip install --upgrade pip

# Install requirements
echo "[INFO] Installing dependencies from requirements.txt..."
pip install -r requirements.txt

# Install Playwright browser
echo "[INFO] Installing Playwright Chromium browser..."
playwright install chromium

# Create copy of .env if it does not exist
if [ ! -f ".env" ]; then
    echo "[INFO] Creating .env from template..."
    cp .env.example .env
    echo "[WARNING] Created .env file. Please edit it to add your ANTHROPIC_API_KEY and DATABASE_URL."
fi

echo "=============================================="
echo "  Setup complete!"
echo "  Please configure your database and .env file."
echo "=============================================="
