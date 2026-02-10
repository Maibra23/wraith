# Wraith - Game Theory Strategy Analyzer
# Run `make help` for targets.
# Backend uses local GGUF models (see .env.example: WRAITH_MODEL_DIR, WRAITH_PRIMARY_MODEL).

.PHONY: help setup-env \
	backend-install backend-run backend-test \
	frontend-install frontend-dev frontend-build \
	test test-unit test-integration test-cov dev \
	api-health llm-check stop

# Default target
help:
	@echo "Wraith - Common commands (run from repo root)"
	@echo ""
	@echo "  make setup-env       Copy .env.example to .env (then set WRAITH_MODEL_DIR if needed)"
	@echo ""
	@echo "  make api-health      Check backend (curl /health; backend must be running)"
	@echo "  make llm-check       Check LLM status (curl /health/llm; backend must be running)"
	@echo ""
	@echo "  make backend-install Create venv + pip install in backend/"
	@echo "  make backend-run     Run FastAPI backend (local LLM; uvicorn from repo root)"
	@echo "  make backend-test   Run backend pytest (from repo root)"
	@echo ""
	@echo "  make frontend-install npm install in frontend/"
	@echo "  make frontend-dev   Run Next.js dev server"
	@echo "  make frontend-build Production build"
	@echo ""
	@echo "  make dev            Start backend + frontend (one terminal). Windows: use two: make backend-run, make frontend-dev"
	@echo "  make stop           Stop processes on ports 8000, 3000"
	@echo ""
	@echo "  make test           Backend tests (all)"
	@echo "  make test-unit      Backend unit tests only"
	@echo "  make test-integration Backend integration tests"
	@echo "  make test-cov       Backend tests with coverage"

# Environment
setup-env:
	cp .env.example .env
	@echo "Created .env - edit WRAITH_MODEL_DIR if your models are elsewhere."

# Health checks (backend must be running: make backend-run)
api-health:
	@echo "Checking backend health (backend must be running on 8000)..."
	@curl -s http://localhost:8000/health || (echo "Failed: is the backend running? (make backend-run)"; exit 1)

llm-check:
	@echo "Checking LLM status (backend must be running on 8000)..."
	@curl -s http://localhost:8000/health/llm || (echo "Failed: start backend first (make backend-run)"; exit 1)

# Stop backend and frontend (by port; cross-platform via scripts/kill_dev_ports.py)
stop:
	@echo "Stopping processes on ports 8000 and 3000..."
	python scripts/kill_dev_ports.py
	@echo "Done."

# Backend: create venv, then install deps (activate venv first on Windows: backend\venv\Scripts\activate)
backend-install:
	cd backend && python -m venv venv
	@echo "Venv created. Activate it then run: pip install -r backend/requirements.txt"
	@echo "  Windows: backend\\venv\\Scripts\\activate"
	@echo "  macOS/Linux: source backend/venv/bin/activate"

# Run from repo root so 'backend.src' imports resolve. Use "make stop" to free port 8000.
# Alternative: python run_backend.py (binds 0.0.0.0:8000)
backend-run:
	uvicorn backend.src.api.main:app --reload --host 127.0.0.1 --port 8000

# Pytest must run from repo root so backend package resolves (tests use "from backend.src...").
# Cross-platform: use python -m pytest with path in Python so Windows cmd works.
backend-test:
	python -c "import sys; sys.path.insert(0, '.'); import pytest; sys.exit(pytest.main(['-v', 'backend/tests/']))"

# Frontend
frontend-install:
	cd frontend && npm install

frontend-dev:
	cd frontend && npm run dev

frontend-build:
	cd frontend && npm run build

# Tests (from repo root; path set in Python for Windows compatibility)
test:
	python -c "import sys; sys.path.insert(0, '.'); import pytest; sys.exit(pytest.main(['-v', 'backend/tests/']))"

test-unit:
	python -c "import sys; sys.path.insert(0, '.'); import pytest; sys.exit(pytest.main(['-v', 'backend/tests/unit/']))"

test-integration:
	python -c "import sys; sys.path.insert(0, '.'); import pytest; sys.exit(pytest.main(['-v', 'backend/tests/integration/']))"

test-cov:
	python -c "import sys; sys.path.insert(0, '.'); import pytest; sys.exit(pytest.main(['-v', 'backend/tests/', '--cov=backend', '--cov-report=term-missing']))"

# Run both backend and frontend in one terminal (logs from both stream together).
# Backend must run from repo root so 'backend' package resolves.
# Requires Node (for npx). If it fails, use two terminals: make backend-run, make frontend-dev.
dev:
	@echo "Starting backend + frontend (all logs in this terminal)..."
	npx concurrently -k -n backend,frontend "uvicorn backend.src.api.main:app --reload --host 127.0.0.1 --port 8000" "cd frontend && npm run dev"
