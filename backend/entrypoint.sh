#!/bin/bash
set -e

echo "Waiting for PostgreSQL..."
for i in $(seq 1 30); do
  if python -c "import socket; s=socket.socket(); s.settimeout(2); s.connect(('postgres', 5432)); s.close()" 2>/dev/null; then
    echo "PostgreSQL is ready."
    break
  fi
  echo "Attempt $i/30: PostgreSQL not ready yet..."
  sleep 2
done

echo "Waiting for Redis..."
for i in $(seq 1 30); do
  if python -c "import socket; s=socket.socket(); s.settimeout(2); s.connect(('redis', 6379)); s.close()" 2>/dev/null; then
    echo "Redis is ready."
    break
  fi
  echo "Attempt $i/30: Redis not ready yet..."
  sleep 2
done

echo "Running database migrations..."
alembic upgrade head 2>/dev/null || echo "Warning: alembic upgrade skipped or not yet configured."

echo "Starting FastAPI server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
