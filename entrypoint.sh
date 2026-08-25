#!/bin/bash
set -e

# Wait for postgres to be ready using small python check
python -c "
import urllib.parse
import sys
import psycopg2
import time
import os

db_url = os.environ.get('DATABASE_URL')
if not db_url:
    print('DATABASE_URL not set!')
    sys.exit(1)

# Try connecting directly
for i in range(15):
    try:
        conn = psycopg2.connect(db_url)
        conn.close()
        print('Postgres is ready!')
        sys.exit(0)
    except Exception as e:
        print(f'Waiting for Postgres (attempt {i+1}/15)... {e}')
        time.sleep(2)
sys.exit(1)
"

echo "Running DB initialization..."
python -m app.models

echo "Starting: $@"
exec "$@"
