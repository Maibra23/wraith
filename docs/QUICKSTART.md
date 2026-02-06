# Quick start

Get Wraith running locally or with Docker.

## Prerequisites

- **Node.js 18+** – for the frontend
- **Python 3.10+** – for the backend
- **HF_TOKEN** – Hugging Face token with Inference API access (create at [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens))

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

3. Set environment variables (from repo root, copy and edit):

   ```bash
   cp .env.example .env
   # Edit .env and set HF_TOKEN=your_token_here
   ```

4. Run the server (from repo root, or from `backend` with `PYTHONPATH=..` so the `backend` package is found):

   ```bash
   cd backend
   PYTHONPATH=.. uvicorn backend.src.api.main:app --reload --host 0.0.0.0 --port 8000
   ```

   API: http://localhost:8000  
   Docs: http://localhost:8000/docs

## Frontend setup

1. Install dependencies:

   ```bash
   cd frontend
   npm install
   ```

2. Set environment variables:

   ```bash
   # In .env at repo root (or frontend/.env.local)
   NEXT_PUBLIC_API_URL=http://localhost:8000
   ```

3. Run the dev server:

   ```bash
   npm run dev
   ```

   App: http://localhost:3000

## Docker setup

From the repository root:

```bash
cp .env.example .env
# Set HF_TOKEN and optionally NEXT_PUBLIC_API_URL (e.g. http://localhost:8000 for browser)
docker-compose up --build
```

- Backend: http://localhost:8000  
- Frontend: http://localhost:3000  
- Redis: used by backend for rate limiting / session storage when configured

Use `docker-compose up -d` to run in the background. See [docker-compose.yml](../docker-compose.yml) for services and ports.
