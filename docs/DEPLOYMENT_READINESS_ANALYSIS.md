# Deployment Readiness Analysis

**Date:** 2026-02-24  
**Scope:** Production deployment (hybrid architecture: Docker stack + native backend with GPU).  
**Purpose:** Identify gaps and risks before going live.

---

## Executive Summary

| Area | Readiness | Summary |
|------|-----------|--------|
| **Infrastructure** | Ready with gaps | Compose, nginx, Redis, monitoring exist; Prometheus backend target and /metrics missing in hybrid mode. |
| **Configuration** | Partial | .env.example for dev only; no committed production env template; .env.production must stay out of repo. |
| **Secrets** | At risk | If .env.production was ever committed with real keys, treat as compromised and rotate. Use template + vault/env injection. |
| **Security** | Adequate | Rate limiting, optional API keys, CORS, headers in place; CORS allow_origins=["*"] and nginx proxy timeouts need tuning. |
| **CI/CD** | Partial | Tests and image build exist; E2E backend startup is wrong; deploy job is a stub. |
| **Session & state** | Limitation | Sessions are in-memory only; backend restart loses all sessions (no Redis session store). |
| **Documentation** | Good | QUICKSTART, DOCKER_RUN_GUIDE, DEPLOYMENT_PHASES cover runbooks; production env template not committed. |
| **Health & ops** | Partial | /health and /health/llm exist; no /metrics; backend not supervised in Docker (native process). |

**Verdict:** Deployable for a single-node, hybrid Windows deployment with clear runbooks, provided you fix the blocking items below and accept the noted limitations (session loss on restart, no backend metrics scrape in hybrid).

---

## 1. Infrastructure

### 1.1 Docker Compose (production)

- **docker-compose.prod.yml:** Defines nginx, frontend, Redis, Prometheus, Grafana, Loki, Promtail, node-exporter. Backend correctly omitted (runs on host).
- **Networks/volumes:** Separate wraith-network and monitoring; persistent volumes for redis, prometheus, grafana, loki, nginx-certs.
- **Healthchecks:** Present for nginx, frontend, redis.
- **Gap:** Backend is not a service; health of the host process is not reflected in compose. Consider documenting that "backend health = manual or external check."

### 1.2 Nginx

- **TLS:** Uses fullchain.pem / privkey.pem in infrastructure/nginx/ssl. generate-ssl.sh exists for self-signed.
- **Routing:** /api/ and /api/health proxy to host.docker.internal:8000; / to frontend. Correct for hybrid.
- **Rate limiting:** api_limit (10r/s), general_limit (30r/s), conn_limit 10.
- **Gap – timeouts:** proxy_read_timeout and proxy_send_timeout are 120s. Backend inference can run up to 300s (WRAITH_INFERENCE_TIMEOUT). Long analyses may get 504 from nginx before the backend responds. **Recommendation:** Increase to at least 300s for /api/ (or 320s to allow buffer), e.g. proxy_connect_timeout 60s; proxy_send_timeout 320s; proxy_read_timeout 320s;.

### 1.3 Redis

- Used for rate limiting (RATE_LIMIT_STORAGE=redis://...) when set. Exposed on 127.0.0.1:6379 for host backend. Configuration is correct for hybrid.

### 1.4 Prometheus / Grafana / Loki

- **Prometheus:** Scrape config includes job wraith-backend with targets: ['backend:8000'] and metrics_path: /metrics.
  - **Issue 1:** In hybrid mode there is no backend container; backend runs on host. Scrape will fail. **Fix:** For hybrid, set targets to host.docker.internal:8000 (or the host IP reachable from the Docker host). Ensure firewall allows Prometheus container to reach host:8000.
  - **Issue 2:** The FastAPI app does not expose a /metrics endpoint. Scrape will get 404. **Fix:** Either add a /metrics endpoint (e.g. prometheus_client) or remove/disable the wraith-backend job until implemented.

---

## 2. Configuration and Secrets

### 2.1 Environment files

- **.env.example:** Present; targets local dev (WRAITH_*, NEXT_PUBLIC_API_URL, rate limits, no Supabase).
- **.env.production:** Referenced in docs and compose; correctly in .gitignore. No **.env.production.example** is committed.
- **Gap:** Deployers may copy .env.example and guess production values, or create .env.production from scratch. **Recommendation:** Add .env.production.example with placeholder values (empty SUPABASE_URL, placeholder API_KEYS, etc.) and document in DOCKER_RUN_GUIDE or DEPLOYMENT_PHASES.

### 2.2 Secrets in repo

- **Critical:** If .env.production (or any file with real Supabase keys, ANALYTICS_HMAC_KEY, GRAFANA_ADMIN_PASSWORD, API_KEYS) was ever committed, treat those secrets as compromised. Rotate Supabase keys, HMAC key, and Grafana password; use a secrets backend or CI secrets for production.
- **Recommendation:** Never commit .env.production. Use a template; inject production secrets via environment or vault at deploy time.

### 2.3 Production env vars (required for full function)

- **Backend:** WRAITH_MODEL_DIR, WRAITH_PRIMARY_MODEL (optional fallback), REDIS_URL, RATE_LIMIT_STORAGE, FRONTEND_URL; optional API_KEYS, Supabase (SUPABASE_URL, SUPABASE_SERVICE_KEY), ANALYTICS_HMAC_KEY, LOG_LEVEL.
- **Frontend (build-time):** NEXT_PUBLIC_API_URL, NEXT_PUBLIC_SUPABASE_URL, NEXT_PUBLIC_SUPABASE_ANON_KEY, NEXT_PUBLIC_ANALYTICS_ENABLED.
- **Compose:** NEXT_PUBLIC_API_URL and Supabase vars passed as build-args to frontend; .env.production loaded by frontend service. Document that NEXT_PUBLIC_API_URL must match the public URL (e.g. https://wraith.local) so the browser calls the right origin.

---

## 3. Security

### 3.1 Implemented

- Rate limiting (app + nginx); optional API key auth; security headers (X-Frame-Options, X-Content-Type-Options, etc.); CORS middleware; prompt injection / sanitization; secrets manager (env backend).

### 3.2 Gaps / hardening

- **CORS:** allow_origins=["*"] is permissive. For production, set allow_origins to the frontend origin(s) (e.g. https://wraith.local) or derive from FRONTEND_URL.
- **API_KEYS:** Optional; if not set, API is open. For production, recommend setting API_KEYS and documenting how clients send X-API-Key (or use a gateway that injects it).
- **Grafana:** Default admin password in .env.production should be strong and never committed; use env injection.

---

## 4. CI/CD

### 4.1 Pipeline (.github/workflows/ci.yml)

- **Backend tests:** Run from backend dir with PYTHONPATH=backend; pytest with coverage; pip-audit (continue-on-error).
- **Frontend tests:** npm ci, type-check, lint, build with NEXT_PUBLIC_API_URL=http://localhost:8000.
- **E2E:** Uses Redis service; then starts backend and frontend for Playwright.
- **Issue – E2E backend startup:** Step runs `cd backend && uvicorn src.api.main:app` with PYTHONPATH=${{ github.workspace }}/backend. The app code imports `backend.src.*`; with PYTHONPATH=backend the module `backend` is not on the path, so imports will fail. **Fix:** Run from repo root with PYTHONPATH=${{ github.workspace }} and start with `uvicorn backend.src.api.main:app --host 0.0.0.0 --port 8000` (no `cd backend`), or keep `cd backend` and set PYTHONPATH=${{ github.workspace }}.

### 4.2 Build and deploy

- **build-images:** Builds backend and frontend images on push to main/master; push to GHCR; frontend build-args use vars/secrets (NEXT_PUBLIC_API_URL, Supabase).
- **deploy job:** Exists, uses production environment, but only echoes messages; no actual deploy step. **Recommendation:** Add deploy steps (e.g. SSH + docker-compose pull/up, or kubectl, or cloud deploy) or document that deploy is manual.

---

## 5. Backend and Session Storage

### 5.1 Session store

- **Current:** SessionStore in backend/src/utils/session.py is in-memory only (dict with TTL). No Redis-backed session store.
- **Impact:** Backend restart (or crash) loses all analysis sessions; GET /analyze/{id} and refine will 404 for existing sessions.
- **Recommendation:** Either document this as acceptable for MVP (users re-analyze after restart) or implement a Redis-backed session store and wire it when REDIS_URL is set (and keep in-memory for dev).

### 5.2 Rate limiting

- Uses Redis when RATE_LIMIT_STORAGE=redis://...; otherwise memory. Production compose and .env.production use Redis; correct for multi-request consistency.

---

## 6. Backend Process (Hybrid)

### 6.1 Start script

- **scripts/start-backend.ps1:** Loads .env.production; checks Redis and model path; sets PYTHONPATH to project root; runs uvicorn backend.src.api.main:app --host 0.0.0.0 --port 8000 --reload.
- **Gap:** --reload is for development. For production, run without --reload (e.g. as in Dockerfile.prod: no --reload). **Recommendation:** Add a production variant (e.g. start-backend-prod.ps1 or a flag) that omits --reload and optionally uses more workers if you later support CPU-only workers.

### 6.2 Supervision

- Backend is not managed by Docker or a process manager in the doc flow; it is a manual terminal or script. For resilience, consider running it as a Windows Service (e.g. NSSM) or under a supervisor so it restarts on failure.

---

## 7. Frontend Build

- **next.config.js:** output: "standalone" for Docker. Dockerfile.prod uses standalone and copies .next/standalone and .next/static; non-root user; HEALTHCHECK present. Aligned with production run.

---

## 8. Health and Observability

- **/health:** Returns status (healthy/degraded/unhealthy), LLM loaded/active_model, version. Suitable for load balancer or compose health if backend were in Docker.
- **/health/llm:** Raw LLM status. Useful for ops.
- **/metrics:** Not implemented. Prometheus cannot scrape app metrics until this is added or the scrape job is removed/disabled.

---

## 9. Documentation

- **QUICKSTART.md:** Local and Docker dev; accurate.
- **DOCKER_RUN_GUIDE.md:** Hybrid production steps (docker-prod-up, start-backend.ps1, hosts, verify); accurate.
- **DEPLOYMENT_PHASES.md:** Infrastructure and Supabase phases; useful for checklist.
- **Gap:** No single "Production deployment checklist" that ties together: create .env.production from template, set secrets, generate or mount SSL, hosts entry, start Docker, start backend, verify health and frontend. Recommend adding a short checklist to DOCKER_RUN_GUIDE or README.

---

## 10. Checklist: Before First Production Deploy

- [ ] **Secrets:** Ensure .env.production is never committed. Use .env.production.example with placeholders. Rotate any keys if they were ever in repo.
- [ ] **Nginx timeouts:** Increase proxy_read_timeout and proxy_send_timeout for /api/ to at least 300s (e.g. 320s).
- [ ] **Prometheus (hybrid):** Change wraith-backend target to host.docker.internal:8000 (or equivalent) or disable job; add /metrics to backend or remove scrape.
- [ ] **CORS:** Restrict allow_origins to frontend origin(s) in production.
- [ ] **Backend start:** Use a production start command without --reload; consider process supervision (e.g. Windows Service).
- [ ] **CI E2E:** Fix backend start: PYTHONPATH=repo root, uvicorn backend.src.api.main:app.
- [ ] **SSL:** Generate or obtain certs (generate-ssl.sh for self-signed); mount in nginx; document how to switch to Let's Encrypt if needed.
- [ ] **API_KEYS:** Set in production and document for API clients.
- [ ] **Deploy job:** Implement real deploy steps or document manual deploy and image pull/restart.

---

## 11. Optional Improvements

- **Redis session store:** Implement when REDIS_URL is set so sessions survive backend restarts.
- **Backend /metrics:** Expose Prometheus metrics and keep wraith-backend scrape in hybrid (with host target).
- **.env.production.example:** Commit a template; document in deployment docs.
- **Backend health in compose:** If you add a small sidecar or script that checks host:8000/health and exits, you could drive a "backend health" signal; optional.

---

**End of Deployment Readiness Analysis.**
