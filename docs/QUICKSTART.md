# Quick start

Get Wraith running locally or with Docker. The backend uses **local GGUF models** (no Hugging Face or Ollama required for the default path).

## Prerequisites

- **Node.js 18+** – for the frontend
- **Python 3.10+** – for the backend
- **Local LLM models** – GGUF models in a directory (default primary: Qwen3-4B-Instruct-2507-F16.gguf). Default path: `C:\wraith-llm\models` on Windows; set `WRAITH_MODEL_DIR` in `.env` if your models are elsewhere.

## Backend setup

1. Create and activate a virtual environment:

   ```bash
   cd backend
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # macOS/Linux
   source venv/bin/activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Set environment variables (from repo root):

   ```bash
   cp .env.example .env
   # Edit .env: set WRAITH_MODEL_DIR to your model directory if not using default
   # Optional: adjust WRAITH_PRIMARY_MODEL, WRAITH_FALLBACK_MODEL
   ```

4. Run the backend (from **repo root** so the `backend` package resolves):

   ```bash
   # From repo root
   uvicorn backend.src.api.main:app --reload --host 127.0.0.1 --port 8000
   # Or: python run_backend.py   (binds 0.0.0.0:8000)
   # Or: make backend-run
   ```

   API: http://localhost:8000  
   Docs: http://localhost:8000/docs

## Frontend setup

1. Install dependencies:

   ```bash
   cd frontend
   npm install
   # Or: make frontend-install
   ```

2. Ensure the backend URL is set (default in `.env.example`):

   ```bash
   NEXT_PUBLIC_API_URL=http://localhost:8000
   ```

3. Run the dev server:

   ```bash
   npm run dev
   # Or: make frontend-dev
   ```

   App: http://localhost:3000

## Using the web app

1. Start the backend, then the frontend (e.g. two terminals: `make backend-run`, `make frontend-dev`; or `make dev` if you have `npx` and want both in one terminal).
2. Open http://localhost:3000, enter a scenario (e.g. a short negotiation or a two-player game), and click Analyze.
3. Wait for the result. Typical time to first result:
   - **GPU (e.g. 8B quantized):** about **20–50 seconds**
   - **CPU fallback:** about **70–120 seconds** (sometimes up to ~3 minutes for complex cases)
4. Check backend health: `make api-health` or `curl http://localhost:8000/health`. LLM status: `make llm-check` or `curl http://localhost:8000/health/llm`.

## End-to-end timing (until user sees results)

From the moment the user clicks **Analyze** until the results page is shown:

| Setup              | Typical time | Notes                          |
|--------------------|-------------|---------------------------------|
| GPU (8B model)     | 20–50 s     | Most runs; may include disambiguation |
| GPU (worst case)   | 40–70 s     | Low confidence → extra LLM step |
| CPU fallback       | 70–120 s    | No GPU or VRAM cap exceeded     |
| CPU (worst case)   | up to ~3 min| Long inference timeout (180 s)  |

The frontend request timeout for analyze/refine is 300 seconds; the backend inference timeout is 180 seconds so CPU runs can complete.

## Docker setup

From the repository root:

```bash
cp .env.example .env
# Set WRAITH_MODEL_DIR (and optionally NEXT_PUBLIC_API_URL) if needed
docker-compose up --build
```

- Backend: http://localhost:8000  
- Frontend: http://localhost:3000  
- Rate limiting and session storage use in-memory storage (no Redis in default compose)

Use `docker-compose up -d` to run in the background. See [docker-compose.yml](../docker-compose.yml) for services and ports.

## Makefile shortcuts

From repo root:

- `make help` – list all commands  
- `make setup-env` – copy `.env.example` to `.env`  
- `make backend-run` – run backend (local LLM)  
- `make frontend-dev` – run frontend  
- `make api-health` – check backend (requires backend running)  
- `make llm-check` – check LLM status (requires backend running)  
- `make test` – run backend tests  
- `make stop` – stop processes on ports 8000 and 3000  
