#!/bin/sh
set -e

echo "[entrypoint] Waiting for database..."
python -c "
import time, sys
from sqlalchemy import create_engine
from app.config import settings
for i in range(30):
    try:
        create_engine(settings.DATABASE_URL).connect().close()
        print('[entrypoint] Database is reachable')
        sys.exit(0)
    except Exception as e:
        print(f'[entrypoint]  retry {i+1}/30: {e}')
        time.sleep(2)
sys.exit(1)
"

echo "[entrypoint] Running migrations..."
alembic upgrade head

echo "[entrypoint] Bootstrapping admin user..."
python -m app.bootstrap

echo "[entrypoint] Starting application..."
exec "$@"
