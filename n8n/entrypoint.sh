#!/bin/sh
set -e

# Start n8n in background
n8n start &
N8N_PID=$!

# Wait for n8n to be ready
echo "Waiting for n8n to start..."
for i in $(seq 1 60); do
  if wget -qO /dev/null http://localhost:5678/healthz 2>/dev/null; then
    echo "n8n is ready."
    break
  fi
  sleep 1
done

# Import workflows
echo "Importing workflows..."
n8n import:workflow --separate --input=/home/node/.n8n/clean-workflows 2>&1 || true

# Wait for n8n process
wait $N8N_PID
