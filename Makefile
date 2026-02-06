# Wraith - Game Theory Strategy Analyzer
# Run `make help` for targets.

.PHONY: help setup-env ollama-up ollama-down ollama-pull ollama-list \
	backend-install backend-run backend-test \
	frontend-install frontend-dev frontend-build \
	test test-unit test-integration test-cov dev \
	api-health llm-check hf-check verify-hf-token stop

# Run "make backend-install" and "make frontend-install" once. Set HF_TOKEN in .env for analysis.
# Default target
help:
	@echo "Wraith - Common commands (run from repo root)"
	@echo ""
	@echo "  make setup-env       Copy .env.example to .env"
	@echo "  make ollama-up       Start Ollama (Docker)"
	@echo "  make ollama-down     Stop Ollama"
	@echo "  make ollama-pull     Pull Qwen model (qwen3:8b)"
	@echo "  make ollama-list     List Ollama models"
	@echo ""
	@echo "  make api-health      Check backend + LLM (curl /health; backend must be running)"
	@echo "  make llm-check       Verify Ollama LLM (run backend _verify_llm.py; set USE_OLLAMA=1)"
	@echo "  make hf-check       Verify Hugging Face LLM (set HF_TOKEN in .env first)"
	@echo "  make verify-hf-token Verify HF_TOKEN only (whoami + Inference API)"
	@echo ""
	@echo "  make backend-install Create venv + pip install in backend/"
	@echo "  make backend-run     Run FastAPI backend (uvicorn)"
	@echo "  make backend-test    Run backend pytest"
	@echo ""
	@echo "  make frontend-install npm install in frontend/"
	@echo "  make frontend-dev    Run Next.js dev server"
	@echo "  make frontend-build  Production build"
	@echo ""
	@echo "  make dev             Start backend (background) + frontend. On Windows use two terminals: make backend-run, make frontend-dev"
	@echo "  make stop            Stop backend + frontend (kill processes on ports 8000, 3000)"
	@echo ""
	@echo "  make test            Backend tests (all)"
	@echo "  make test-unit       Backend unit tests only"
	@echo "  make test-integration Backend integration tests"
	@echo "  make test-cov        Backend tests with coverage"

# Environment
setup-env:
	cp .env.example .env
	@echo "Created .env - edit if needed."

# Ollama
ollama-up:
	docker-compose up -d
	@echo "Ollama starting. Use 'make ollama-pull' to pull a model."

ollama-down:
	docker-compose down

ollama-pull:
	docker-compose exec ollama ollama pull qwen3:8b

ollama-list:
	docker-compose exec ollama ollama list

# LLM / Hugging Face connection checks
api-health:
	@echo "Checking backend health (backend must be running on 8000)..."
	@curl -s http://localhost:8000/health || echo "Failed: is the backend running? (make backend-run)"

llm-check:
	@echo "Verifying Ollama LLM (set USE_OLLAMA=1 and start Ollama first)..."
	cd backend && python _verify_llm.py

hf-check:
	@echo "Verifying Hugging Face LLM (set HF_TOKEN in .env)..."
	cd backend && python -c 'import asyncio; from src.llm import get_llm_client; c = get_llm_client(); print("LLM client:", type(c).__name__); ok = asyncio.run(c.health_check()); print("Connection:", "OK" if ok else "FAIL"); exit(0 if ok else 1)'

verify-hf-token:
	@echo "Verifying HF_TOKEN (loads .env from repo root)..."
	python scripts/verify_hf_token.py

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
backend-run:
	uvicorn backend.src.api.main:app --reload --host 127.0.0.1 --port 8000

backend-test:
	cd backend && pytest tests/ -v

# Frontend
frontend-install:
	cd frontend && npm install

frontend-dev:
	cd frontend && npm run dev

frontend-build:
	cd frontend && npm run build

# Tests (from repo root; assumes backend venv active or system python)
test:
	cd backend && pytest tests/ -v

test-unit:
	cd backend && pytest tests/unit/ -v

test-integration:
	cd backend && pytest tests/integration/ -v -m integration

test-cov:
	cd backend && pytest tests/ -v --cov=src --cov-report=term-missing

# Run both backend and frontend in one terminal (logs from both stream together).
# Backend must run from repo root so 'backend' package resolves.
# Requires Node (for npx). If it fails, use two terminals: make backend-run, make frontend-dev.
dev:
	@echo "Starting backend + frontend (all logs in this terminal)..."
	npx concurrently -k -n backend,frontend "uvicorn backend.src.api.main:app --reload --host 127.0.0.1 --port 8000" "cd frontend && npm run dev"
