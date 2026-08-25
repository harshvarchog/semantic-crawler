# Use official Playwright Python image which comes pre-loaded with browser binaries and OS dependencies
FROM mcr.microsoft.com/playwright/python:v1.48.0-noble

WORKDIR /app

# Install system dependencies (like build essentials for packages)
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements file
COPY requirements.txt .

# Install Python requirements
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app/ ./app/
COPY workers/ ./workers/

# Create a shell script to run database migrations and start the service
COPY entrypoint.sh .
RUN chmod +x entrypoint.sh

# Default entrypoint
ENTRYPOINT ["./entrypoint.sh"]
