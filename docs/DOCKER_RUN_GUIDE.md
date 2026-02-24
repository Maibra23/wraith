# Wraith: Run the Project with Docker (Hybrid Architecture)

This guide explains how to run Wraith using the Hybrid Architecture, where infrastructure runs in Docker but the backend runs natively on your Windows machine for GPU access.

---

## Why Hybrid Architecture?

Windows Docker Desktop cannot pass through AMD GPUs (no ROCm/Vulkan support in containers). Running the backend in Docker means CPU-only inference, which takes 70-120 seconds per request — unusable.

Hybrid Architecture:
- Dockerized: nginx, frontend, Redis, monitoring (Prometheus, Grafana, Loki)
- Native on host: Backend with GPU access (2-5 second inference)

This gives you the best of both worlds: containerized infrastructure with fast GPU inference.

---

## Prerequisites

1. Docker Desktop installed and running
2. Python 3.11+ installed on Windows
3. Your GGUF model file(s) in your models directory (e.g. `C:\wraith-llm\models`)
4. `.env.production` configured with your Supabase keys

---

## Step 1: Configure Environment

Edit `.env.production` in the project root. Key settings for hybrid mode:

```
# Models directory (Windows path; use your actual path, e.g. C:\wraith-llm\models)
WRAITH_MODEL_DIR=C:/wraith-llm/models

# Redis connects to localhost (Docker exposes it)
REDIS_URL=redis://localhost:6379/0
RATE_LIMIT_STORAGE=redis://localhost:6379/1

# API URL: use same host as the app and include /api so nginx proxies to the backend
# (e.g. https://wraith.local/api or https://localhost/api)
NEXT_PUBLIC_API_URL=https://wraith.local/api
```

Set your Supabase keys:
- SUPABASE_URL
- SUPABASE_SERVICE_KEY
- NEXT_PUBLIC_SUPABASE_URL
- NEXT_PUBLIC_SUPABASE_ANON_KEY

---

## Step 2: Add Local Hostnames

Add to `C:\Windows\System32\drivers\etc\hosts` (as Administrator):

```
127.0.0.1 wraith.local
```

---

## Step 3: Start Docker Services

Open a terminal in the project root and run:

```powershell
make docker-prod-up
```

Or without Make:

```powershell
docker compose -f docker-compose.prod.yml up -d
```

This starts:
- nginx (reverse proxy, HTTPS on ports 80/443)
- frontend (Next.js)
- Redis (sessions and rate limiting, exposed on localhost:6379)
- Prometheus, Grafana, Loki, Promtail (monitoring)

First run will build the frontend image; this takes a few minutes.

---

## Step 4: Start the Backend (Native)

Open a NEW terminal in the project root and run:

```powershell
make backend-run-prod
```

Or run the script directly:
```powershell
.\scripts\start-backend.ps1
```

Or use the batch file:
```cmd
scripts\start-backend.bat
```

Or manually (set PYTHONPATH and load .env.production first):
```powershell
$env:PYTHONPATH = "C:\path\to\wraith"
python -m uvicorn backend.src.api.main:app --host 0.0.0.0 --port 8000
```

The script will:
1. Load environment variables from `.env.production`
2. Check Redis is reachable
3. Check the model file exists
4. Start uvicorn with GPU access

Wait for the model to load (30-60 seconds on first start).

---

## Step 5: Verify Everything Works

1. Check Docker services:
   ```powershell
   make docker-prod-ps
   ```
   Or: `docker compose -f docker-compose.prod.yml ps`. All should show "running" or "Up".

2. Check backend health:
   ```powershell
   curl http://localhost:8000/health
   ```
   Should return `{"status":"healthy",...}`

3. Open the app:
   https://wraith.local
   
   Accept the self-signed certificate warning.

4. Check Grafana:
   http://localhost:3001
   Login: admin / (password from GRAFANA_ADMIN_PASSWORD in .env.production)

---

## Architecture Overview

```
                    INTERNET
                        │
                        ▼
    ┌───────────────────────────────────────┐
    │           nginx (Docker)              │
    │         ports 80, 443                 │
    │    TLS termination, rate limiting     │
    └───────────────┬───────────────────────┘
                    │
        ┌───────────┴───────────┐
        ▼                       ▼
┌───────────────┐      ┌───────────────────┐
│   Frontend    │      │     Backend       │
│   (Docker)    │      │  (Native/Host)    │
│   Next.js     │      │  FastAPI + GPU    │
│   port 3000   │      │  port 8000        │
└───────────────┘      └─────────┬─────────┘
                                 │
                                 ▼
                       ┌─────────────────┐
                       │  Redis (Docker) │
                       │  port 6379      │
                       └─────────────────┘
```

nginx proxies:
- `/` → frontend (Docker)
- `/api/*` → backend (host.docker.internal:8000)

---

## Common Commands (Makefile)

From the project root you can use:

| Action | Command |
|--------|---------|
| Start Docker stack | `make docker-prod-up` |
| Start backend (hybrid) | `make backend-run-prod` (in a second terminal) |
| Show Docker status | `make docker-prod-ps` |
| Stream Docker logs | `make docker-prod-logs` |
| Stop Docker stack | `make docker-prod-down` |
| Rebuild frontend image | `make docker-prod-build` |
| Check backend health | `make api-health` (backend must be running) |

### Start everything
```powershell
# Terminal 1: Docker services
make docker-prod-up

# Terminal 2: Backend (keep open)
make backend-run-prod
```

### Stop everything
```powershell
# Stop backend: Ctrl+C in the backend terminal

# Stop Docker services
make docker-prod-down
```

### View logs
```powershell
# Docker service logs
make docker-prod-logs
# Or for a single service:
docker compose -f docker-compose.prod.yml logs -f nginx
docker compose -f docker-compose.prod.yml logs -f frontend

# Backend logs: visible in the terminal running make backend-run-prod (or start-backend.ps1)
```

### Rebuild frontend after code changes
```powershell
make docker-prod-build
```

---

## Troubleshooting

### Backend won't start: "Redis not reachable"
Ensure Docker services are running first:
```powershell
docker compose -f docker-compose.prod.yml up -d
```
Check Redis:
```powershell
docker compose -f docker-compose.prod.yml ps redis
```

### Backend won't start: "Model not found"
Check your `WRAITH_MODEL_DIR` in `.env.production` points to the correct Windows path (e.g. `C:/wraith-llm/models`).
Ensure the model filename matches `WRAITH_PRIMARY_MODEL`.

### Frontend shows "502 Bad Gateway"
The backend isn't running or isn't reachable. Start the backend:
```powershell
.\scripts\start-backend.ps1
```

### "Connection refused" to wraith.local
1. Check nginx is running: `docker compose -f docker-compose.prod.yml ps nginx`
2. Ensure hosts file has: `127.0.0.1 wraith.local`
3. Use https:// not http://

### Slow inference (70+ seconds)
If inference is slow, the GPU isn't being used. Check:
1. Vulkan drivers are installed
2. `WRAITH_GPU_LAYERS=-1` in `.env.production`
3. Backend shows "GPU layers: -1" on startup

---

## Summary

1. `make docker-prod-up` (starts Docker: nginx, frontend, Redis, monitoring)
2. `make backend-run-prod` (starts backend with GPU; or `.\scripts\start-backend.ps1`)
3. Add `127.0.0.1 wraith.local` to hosts (as Administrator) then open https://wraith.local

The backend runs natively to use your GPU. Everything else runs in Docker. See `make help` for all targets.
