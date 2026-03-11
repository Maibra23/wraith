#!/usr/bin/env bash
# Wraith backend startup (Mac/Linux). For hybrid/prod use .env.production.
# Run from repo root. For HF-only, .env is enough; no Redis required.

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
ENV_FILE="${PROJECT_ROOT}/.env.production"

if [ -f "$ENV_FILE" ]; then
  echo "Loading environment from .env.production..."
  set -a
  source "$ENV_FILE" 2>/dev/null || true
  set +a
fi

export PYTHONPATH="$PROJECT_ROOT"
cd "$PROJECT_ROOT"
# Standard resolution: python3.11 (macOS standard), then python3, then python
PYTHON=$(command -v python3.11 2>/dev/null || command -v python3 2>/dev/null || command -v python 2>/dev/null)
echo "Starting backend (0.0.0.0:8000) with $PYTHON..."
exec "$PYTHON" -m uvicorn backend.src.api.main:app --host 0.0.0.0 --port 8000 --reload
