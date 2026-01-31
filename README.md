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

### Running Tests

```bash
cd backend
pytest
```

### API Documentation

Once the backend is running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Environment Variables

| Variable        | Default                    | Description           |
|-----------------|----------------------------|-----------------------|
| OLLAMA_BASE_URL | http://localhost:11434     | Ollama API endpoint   |
| OLLAMA_MODEL    | qwen3:8b                 | Model to use          |
