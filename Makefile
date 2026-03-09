# Wraith - Game Theory Strategy Analyzer
# Run `make help` for targets.
# Backend: HF serverless (default when HF_TOKEN set) or local GGUF (set WRAITH_LLM_PROVIDER=local and WRAITH_MODEL_DIR).
# Makefile works on macOS and Windows (PowerShell for backend-run-prod on Windows, shell on Mac/Linux).
# Python: 3.11 is the standard; Make resolves python3.11 then python3 then python.

# Detect OS for targets that differ (Windows vs Mac/Linux)
UNAME_S := $(shell uname -s 2>/dev/null || echo Unknown)
# Resolve Python: prefer 3.11, then python3, then python (used in recipes via PYTHON_RESOLVE)
PYTHON_RESOLVE = command -v python3.11 2>/dev/null || command -v python3 2>/dev/null || command -v python 2>/dev/null
ifeq ($(UNAME_S),Darwin)
  OS = macos
else ifeq ($(UNAME_S),Linux)
  OS = linux
else
  OS = windows
endif

.PHONY: help setup-env \
	backend-install backend-run backend-run-prod \
	frontend-install frontend-dev frontend-build \
	docker-frontend docker-prod-up docker-prod-down docker-prod-ps docker-prod-logs docker-prod-build \
	dev \
	api-health llm-check python-check stop

# Default target
help:
	@echo "Wraith - Common commands (run from repo root)"
	@echo ""
	@echo "  make setup-env       Copy .env.example to .env (then set WRAITH_MODEL_DIR if needed)"
	@echo ""
	@echo "  make api-health     Check backend (curl /health; backend must be running)"
	@echo "  make llm-check      Check LLM status (curl /health/llm; backend must be running)"
	@echo "  make python-check  Verify Python (prefers 3.11; version, path, import test). No pyenv required."
	@echo ""
	@echo "  make backend-install   Create venv + pip install in backend/"
	@echo "  make backend-run       Run FastAPI backend (dev; 127.0.0.1:8000)"
	@echo "  make backend-run-prod  Run backend for hybrid/prod (loads .env.production, 0.0.0.0:8000). Windows: uses scripts/start-backend.ps1"
	@echo ""
	@echo "  make frontend-install  npm install in frontend/"
	@echo "  make frontend-dev      Run Next.js dev server"
	@echo "  make frontend-build   Production build"
	@echo ""
	@echo "  make dev              Start backend + frontend on host (one terminal). GPU works."
	@echo "  make docker-frontend  Start only frontend in Docker (run backend with make backend-run in another terminal)"
	@echo ""
	@echo "  Docker (prod / hybrid):"
	@echo "  make docker-prod-up    Start Docker stack (nginx, frontend, Redis, monitoring). Then run make backend-run-prod in another terminal."
	@echo "  make docker-prod-down  Stop Docker stack"
	@echo "  make docker-prod-ps    Show Docker prod services status"
	@echo "  make docker-prod-logs  Stream Docker prod logs"
	@echo "  make docker-prod-build Rebuild and start frontend image"
	@echo ""
	@echo "  make stop             Stop processes on ports 8000, 3000"

# Environment (cp works on macOS/Linux and in Git Bash on Windows)
setup-env:
	cp .env.example .env
	@echo "Created .env - set HF_TOKEN for HuggingFace (Mac: HF-only, no local LLM). On Windows with local LLM set WRAITH_MODEL_DIR."

# Verify Python (prefer 3.11). Version, path, backend import. Warns if not 3.11 (project standard).
python-check:
	@PYTHON=$$($(PYTHON_RESOLVE)); \
	if [ -z "$$PYTHON" ]; then echo "No python3.11, python3, or python found."; exit 1; fi; \
	echo "Python version:"; $$PYTHON --version; \
	echo "Executable:"; $$PYTHON -c "import sys; print(sys.executable)"; \
	ver=$$($$PYTHON -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>/dev/null); \
	if [ "$$ver" != "3.11" ]; then echo "WARNING: Project standard is Python 3.11 (you have $$ver). Install: brew install python@3.11"; fi; \
	echo "Backend import test:"; \
	PYTHONPATH=. $$PYTHON -c "import backend.src.api.main; print('OK')"; \
	echo "python-check passed."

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
	@PYTHON=$$($(PYTHON_RESOLVE)); $$PYTHON scripts/kill_dev_ports.py 2>/dev/null || true
	@echo "Done."

# Backend: create venv, then install deps (activate venv first)
backend-install:
	@PYTHON=$$($(PYTHON_RESOLVE)); cd backend && $$PYTHON -m venv venv
	@echo "Venv created. Activate it then run: pip install -r backend/requirements.txt"
	@echo "  Windows: backend\\venv\\Scripts\\activate"
	@echo "  macOS/Linux: source backend/venv/bin/activate"

# Run from repo root so 'backend.src' imports resolve. Use "make stop" to free port 8000.
backend-run:
	@PYTHON=$$($(PYTHON_RESOLVE)); $$PYTHON -m uvicorn backend.src.api.main:app --reload --host 127.0.0.1 --port 8000

# Frontend
frontend-install:
	cd frontend && npm install

frontend-dev:
	cd frontend && npm run dev

frontend-build:
	cd frontend && npm run build

# Hybrid A1: frontend in Docker; run backend on host with make backend-run (GPU).
docker-frontend:
	@echo "Starting frontend in Docker (no backend). Run backend on host: make backend-run"
	docker compose up --no-deps frontend

# -----------------------------------------------------------------------------
# Docker prod (hybrid): nginx, frontend, Redis, monitoring. Backend runs on host.
# See docs/DOCKER_RUN_GUIDE.md. Use .env.production (WRAITH_MODEL_DIR e.g. C:/wraith-llm/models).
# -----------------------------------------------------------------------------
docker-prod-up:
	@echo "Starting Docker stack (nginx, frontend, Redis, monitoring)..."
	docker compose -f docker-compose.prod.yml up -d
	@echo "Done. Start backend with: make backend-run-prod  (in another terminal)"

docker-prod-down:
	docker compose -f docker-compose.prod.yml down

docker-prod-ps:
	docker compose -f docker-compose.prod.yml ps

docker-prod-logs:
	docker compose -f docker-compose.prod.yml logs -f

docker-prod-build:
	@echo "Rebuilding frontend and starting Docker stack..."
	docker compose -f docker-compose.prod.yml up -d --build frontend

# Backend for hybrid/prod: loads .env.production (if present), binds 0.0.0.0:8000.
# Windows: scripts/start-backend.ps1 (local LLM + Redis). macOS/Linux: scripts/start-backend.sh (HF or local).
backend-run-prod:
	@echo "Starting backend (hybrid/prod)..."
	@if [ "$(OS)" = "windows" ]; then powershell -ExecutionPolicy Bypass -NoProfile -File scripts/start-backend.ps1; else bash scripts/start-backend.sh; fi

# Run both backend and frontend in one terminal (logs from both stream together).
# Backend must run from repo root so 'backend' package resolves. Requires Node (npx).
# Frontend: Next.js 16 needs Node >= 20; use nvm if available so 'make dev' works with Node 18 default.
dev:
	@echo "Starting backend + frontend (all logs in this terminal)..."
	@PYTHON=$$($(PYTHON_RESOLVE)); \
	NVM_SCRIPT="$${NVM_DIR:-$$HOME/.nvm}/nvm.sh"; \
	FRONT_CMD="cd frontend && npm run dev"; \
	if [ -f "$$NVM_SCRIPT" ]; then \
	  FRONT_CMD=". $$NVM_SCRIPT && nvm use 22 2>/dev/null || nvm use 20 2>/dev/null || true; cd frontend && npm run dev"; \
	fi; \
	npx concurrently -k -n backend,frontend "$$PYTHON -m uvicorn backend.src.api.main:app --reload --host 127.0.0.1 --port 8000" "bash -c '$$FRONT_CMD'"
