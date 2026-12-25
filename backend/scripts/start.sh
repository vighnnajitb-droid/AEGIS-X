#!/usr/bin/env bash
set -euo pipefail

echo "Running Alembic database migrations..."
alembic upgrade head

echo "Starting AEGIS-X FastAPI server on 0.0.0.0:${PORT:-8000}..."
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
