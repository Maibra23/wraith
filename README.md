# Wraith - Game Theory Strategy Analyzer

A game theory analysis tool powered by LLM (Qwen via Ollama) with mathematical verification.

## Prerequisites

- Docker and Docker Compose
- Python 3.11+
- Node.js 18+

## Quick Start

### 1. Start Ollama Service

```bash
docker-compose up -d
```

### 2. Pull the Qwen Model

```bash
docker exec -it wraith-ollama-1 ollama pull qwen3:8b
```

### 3. Verify Ollama is Running

```bash
docker exec wraith-ollama-1 ollama list
```

### 4. Set Up Environment

Copy the example environment file:

```bash
cp .env.example .env
```

### 5. Backend Setup

```bash
cd backend
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 6. Frontend Setup

```bash
cd frontend
npm install
```

## Project Structure

```
wraith/
├── specs/              # Specifications (source of truth)
├── backend/            # FastAPI backend
│   ├── src/            # Source code
│   └── tests/          # Unit and integration tests
├── frontend/           # Next.js frontend
├── docker-compose.yml  # Ollama service
└── README.md
```

## Services

| Service | Port  | Description         |
|---------|-------|---------------------|
| Ollama  | 11434 | LLM inference server |

## Development

### Using the Makefile

From the repo root you can run:

```bash
make help              # List all targets
make setup-env         # Copy .env.example to .env
make ollama-up         # Start Ollama (Docker)
make ollama-pull       # Pull Qwen model
make backend-install   # Create backend venv (then activate and pip install)
make backend-run       # Run FastAPI backend
make frontend-install  # npm install in frontend
make frontend-dev      # Run Next.js dev server
make test              # Backend pytest
make test-unit         # Backend unit tests only
make test-cov          # Backend tests with coverage
make api-health        # Check backend + LLM (curl /health; backend must be running)
make llm-check         # Verify Ollama LLM (set USE_OLLAMA=1, then run)
make hf-check          # Verify Hugging Face LLM (set HF_TOKEN in .env, then run)
make stop              # Stop backend + frontend (kill processes on 8000, 3000)
```

You need `make` installed (e.g. Git for Windows includes it in Git Bash, or use WSL/macOS/Linux).

### Running Tests

```bash
cd backend
pytest
```

Or from repo root: `make test`

### API Documentation

Once the backend is running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Environment Variables

| Variable        | Default                    | Description           |
|-----------------|----------------------------|-----------------------|
| OLLAMA_BASE_URL | http://localhost:11434     | Ollama API endpoint   |
| OLLAMA_MODEL    | qwen3:8b                 | Model to use          |
