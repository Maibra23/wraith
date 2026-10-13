# Wraith Deployment Architecture and Operational Workflow

This document is the complete technical reference for the Wraith deployment infrastructure. It explains how the system is deployed, how components interact, and how to maintain, update, redeploy, and troubleshoot the system. Use it after deployment has been fully completed.

For procedure-specific details (e.g. initial Vercel/Supabase setup, Fly.io execution log), see the cross-referenced docs listed in each section.

---

## 1. Deployment Overview

### 1.1 High-Level Architecture

Wraith runs as a distributed system with four main parts:

- **User browser** – Loads the frontend and submits game-theory scenarios.
- **Frontend (Vercel)** – Next.js app that serves the UI and calls the backend API and Supabase for analytics.
- **Backend (Fly.io)** – FastAPI service that runs the analysis pipeline (parse, classify, solve, verify, explain) and calls the HuggingFace Inference API for LLM tasks.
- **Supabase** – Used for analytics and diagnostics only: event ingestion via an Edge Function and Postgres storage. It is not used for user authentication or for storing primary application state (e.g. portfolios or results); that state lives in backend sessions and frontend.

GitHub holds the source code and runs CI (tests and Docker image builds). Vercel is connected to GitHub and deploys the frontend automatically on push. The backend is deployed to Fly.io manually (or via a future CI step). HuggingFace provides serverless LLM inference.

### 1.2 Architecture Diagram

```mermaid
flowchart LR
  subgraph UserLayer [User]
    Browser[Browser]
  end
  subgraph Source [Source and CI]
    GitHub[GitHub]
  end
  subgraph FrontendLayer [Frontend]
    Vercel[Vercel Next.js]
  end
  subgraph BackendLayer [Backend]
    FlyIO[Fly.io FastAPI]
  end
  subgraph External [External Services]
    HF[HuggingFace API]
    SupabaseEdge[Supabase Edge Function]
    SupabaseDB[(Supabase Postgres)]
  end
  GitHub -->|push triggers| Vercel
  GitHub -->|manual or future CI| FlyIO
  Browser --> Vercel
  Vercel -->|HTTPS API| FlyIO
  Vercel -->|POST ingest-events| SupabaseEdge
  FlyIO -->|LLM calls| HF
  FlyIO -->|service_role writes| SupabaseDB
  SupabaseEdge -->|writes| SupabaseDB
```

### 1.3 Component Roles

| Component | Role |
|-----------|------|
| **GitHub** | Source repository; runs CI (backend/frontend tests, E2E, security scan, Docker image build). Does not run Fly.io deploy; Vercel deploys via its own GitHub integration. |
| **Vercel** | Hosts and serves the Next.js frontend; builds on push (e.g. from main); provides production and preview URLs. |
| **Fly.io** | Runs the FastAPI backend (wraith-api); handles /analyze, /health, rate limiting, CORS; scales with auto_stop/auto_start. |
| **Supabase** | Analytics and diagnostics: Postgres tables (analytics, diagnostics, analytics_private), Edge Function ingest-events for frontend event batches; backend uses service_role to write execution data. No Supabase Auth for app users. |
| **Frontend** | Next.js app; calls backend via NEXT_PUBLIC_API_URL; sends analytics to Supabase Edge Function. |
| **Backend** | FastAPI; orchestrates pipeline and calls HuggingFace; optionally logs analytics to Supabase. |

### 1.4 Request and Data Flow

1. **Analysis flow:** User enters a scenario in the frontend. Frontend POSTs to the backend (e.g. POST /analyze/). Backend parses, classifies, solves, verifies, and explains using the HuggingFace API, then returns the result. Frontend displays results and supports refine (POST /analyze/{id}/refine).
2. **Analytics (frontend):** Frontend batches behavioral events and POSTs them to the Supabase Edge Function (ingest-events). The Edge Function validates and writes to Postgres (users, client_sessions, events, etc.).
3. **Analytics (backend):** Backend uses the Supabase client (service_role) to record pipeline executions (and optionally errors) in analytics and diagnostics tables.

---

## 2. Frontend Service Documentation (Vercel)

### 2.1 How Vercel Works in the Project

Vercel hosts and serves the Wraith Next.js frontend.

- **Build:** Uses `npm run build`; output directory is `.next` (see frontend/vercel.json).
- **Region:** Deployment region is set to `arn1` in vercel.json.
- **Security headers:** Global headers are set in vercel.json: X-Content-Type-Options: nosniff, X-Frame-Options: DENY, Referrer-Policy: strict-origin-when-cross-origin.
- **Connection to GitHub:** The Vercel project is linked to the Wraith GitHub repository. Pushes to the configured production branch (e.g. main) trigger a production deployment; other branches or pull requests get preview deployments.

The repository’s CI workflow (e.g. .github/workflows/ci.yml) runs tests and may build Docker images; it does not deploy to Vercel. Vercel’s own GitHub integration performs the deploy when it detects a push.

### 2.2 GitHub Integration

- **Commits and deployments:** Pushing to the production branch triggers a new Vercel build and deployment. Each deployment gets a unique URL; the production domain (e.g. wraith-strategies.vercel.app or a custom domain) is updated to the latest successful production deployment.
- **Automatic deployments:** No manual step is required for production after a push; Vercel builds and deploys automatically.
- **Preview deployments:** Pushes to other branches or opening a PR create preview deployments with distinct URLs so you can test before merging.

### 2.3 Integration With Other Services

- **Backend (Fly.io):** The frontend calls the backend for all analysis operations. The base URL is set by the environment variable NEXT_PUBLIC_API_URL (e.g. https://wraith-api.fly.dev). Used for: POST /analyze/, GET /analyze/{id}, POST /analyze/{id}/refine. The backend must list the Vercel origin in ALLOWED_ORIGINS for CORS.
- **Supabase:** The frontend uses NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY to send batched analytics events to the Supabase Edge Function at /functions/v1/ingest-events. There are no other direct external APIs from the frontend.

### 2.4 Updating the Frontend

**Normal workflow (automatic):**

1. Edit code locally in the frontend directory.
2. Commit and push to GitHub (e.g. to main for production, or to another branch for a preview).
3. Vercel detects the push and runs the build and deployment.
4. Production or preview URL is updated when the build succeeds.

**Manual redeploy:**

- In the Vercel Dashboard: open the project → Deployments → find the deployment you want → use the menu (e.g. Redeploy for the latest, or Promote to Production for an older deployment).

**Optional (Vercel CLI):**

- From the frontend directory: `vercel` (preview) or `vercel --prod` (production). Use `vercel env pull` to pull environment variables locally. See Vercel docs for CLI-based deployment.

---

## 3. Supabase Integration

### 3.1 Purpose of Supabase in the Project

Supabase is used only for analytics and diagnostics:

- **Analytics:** Event ingestion (frontend and backend), session and execution tracking, pipeline metrics, materialized views for dashboards.
- **Diagnostics:** Error events and optional sensitive samples (analytics_private) for QA/model improvement.

Supabase is not used for:

- User authentication for the application.
- Storing primary application state (e.g. portfolios or analysis results). Analysis state is kept in the backend (session) and frontend.

### 3.2 Database Structure

**Schemas**

- **analytics** – Tier-1 non-sensitive behavioral and pipeline data (users, sessions, events, executions, refinements).
- **diagnostics** – Backend error details (error_events).
- **analytics_private** – Tier-2 restricted data (e.g. scenario_samples) with shorter retention.

**Core tables (analytics)**

- **analytics.users** – Anonymous user identity. Key fields: user_id (PK), created_at, first_seen_at, last_seen_at, consent_state.
- **analytics.client_sessions** – Browser session lifecycle. Key fields: client_session_id (PK), user_id (FK to users), started_at, last_seen_at, ended_at, duration_ms, entry_path, referrer, device_family, os_family, browser_family, country_code, page_views, events_count, analyses_count, converted, conversion_types.
- **analytics.analysis_sessions** – Container for each analysis run. Key fields: analysis_id (PK), client_session_id (FK), user_id (FK), created_at, last_updated_at, current_iteration.
- **analytics.analysis_executions** – One row per pipeline run (initial analyze or refine). Key fields: execution_id (PK), analysis_id (FK), iteration, execution_kind (analyze/refine), request_id, api_route, scenario_hmac, scenario_length, parameter_updates (JSONB), stage timings (parse_duration_ms, classify_duration_ms, solve_duration_ms, etc.), game_type, classification_confidence, used_llm_disambiguation, verification_status, success, error_kind, error_code.
- **analytics.events** – Behavioral event log. Key fields: event_id (PK), user_id, client_session_id, analysis_id (nullable), event_time, origin, category, name, page_path, component, schema_version, properties (JSONB).
- **analytics.refinements** – Refinement operations: refinement_id, analysis_id, execution_id, user_id, client_session_id, refinement_number, parameters_changed (JSONB), duration_ms, created_at.

**Other tables**

- **diagnostics.error_events** – id, user_id, client_session_id, analysis_id, request_id, pipeline_stage, error_kind, error_message, stack_trace, context (JSONB), created_at.
- **analytics_private.scenario_samples** – id, analysis_id, execution_id, created_at, redaction_version, scenario_redacted, game_context_redacted, labels (JSONB). Short retention (e.g. 30 days).

**Relationships**

- users ← client_sessions (user_id) ← analysis_sessions (client_session_id) ← analysis_executions (analysis_id).
- events reference user_id, client_session_id, and optionally analysis_id.
- RLS is enabled on all tables; writes are done with service_role (Edge Function and backend).

**Materialized views (analytics)**

- daily_metrics, game_type_metrics, pipeline_stage_metrics, hourly_activity, error_distribution, engagement_funnel, classification_quality. See supabase/migrations/20240101000002_create_materialized_views.sql.

**Examples**

- **User record:** Created/updated via analytics.upsert_user(user_id, consent_state).
- **Pipeline run:** Stored via analytics.record_execution(...) with timings, game_type, success, etc.
- **Frontend events:** Inserted in batch via analytics.batch_insert_events(events_jsonb) from the Edge Function after validation.

Full schema and function definitions: supabase/migrations/ (20240101000000, 20240101000001, 20240101000002, 20240101000003). Detailed reference: docs/SUPABASE_ANALYTICS.md.

### 3.3 Data Flow

- **Frontend → Supabase:** Frontend analytics client batches events and POSTs to https://&lt;project-ref&gt;.supabase.co/functions/v1/ingest-events. The ingest-events Edge Function validates payloads, upserts user/session, and calls batch_insert_events (and related functions). The frontend does not access Postgres directly; it only calls the Edge Function with the anon key.
- **Backend → Supabase:** Backend uses SUPABASE_URL and SUPABASE_SERVICE_KEY (service role) to write execution records (and optionally error events) via the Supabase client. No Edge Function in the path for backend writes.

### 3.4 Integration With Other Services

- **Frontend (Vercel):** Frontend sends events to the Supabase Edge Function ingest-events. CORS for the function must allow the Vercel origin.
- **Backend (Fly.io):** Backend uses the Supabase client to write to Postgres. Secrets SUPABASE_URL and SUPABASE_SERVICE_KEY are set in Fly.io (e.g. via fly secrets set).
- **GitHub:** The repo does not run Supabase migrations in CI. Migrations are applied manually (Supabase Dashboard SQL Editor or Supabase CLI: supabase db push / supabase migration up).

---

## 4. Backend Service Documentation (Fly.io)

### 4.1 Responsibilities

The backend (FastAPI) is responsible for:

- **API endpoints:** POST /analyze/, GET /analyze/{id}, POST /analyze/{id}/refine, GET /health, GET /health/llm, GET /health/analytics.
- **Pipeline:** Parse scenario, classify game type, solve, verify, explain; uses HuggingFace Inference API for parse, disambiguation, and explanation.
- **Rate limiting:** Configured in fly.toml (e.g. RATE_LIMIT_ANALYZE, RATE_LIMIT_HEALTH); storage can be memory or Redis.
- **CORS:** Allowed origins from ALLOWED_ORIGINS (must include the Vercel production and preview URLs as needed).
- **Analytics:** Optional logging of pipeline executions to Supabase via the analytics client (SUPABASE_URL, SUPABASE_SERVICE_KEY, ANALYTICS_ENABLED).

### 4.2 Deployment on Fly.io

- **App name:** wraith-api (see backend/fly.toml).
- **Region:** arn (Stockholm).
- **Build:** Dockerfile.flyio in the backend directory; uses requirements-cloud.txt (no local LLM dependencies). Deploy with: `fly deploy --dockerfile Dockerfile.flyio --app wraith-api` (from repo root with correct context, or from backend if Dockerfile path is set accordingly).
- **VM:** shared-cpu-1x, 1024 MB RAM (fly.toml [[vm]]).
- **HTTP service:** internal_port 8000, force_https true, auto_stop_machines / auto_start_machines. Health check: GET /health every 30s (grace_period 30s, interval 30s).
- **Secrets (set via fly secrets set):** HF_TOKEN (required), ALLOWED_ORIGINS (required), SUPABASE_URL, SUPABASE_SERVICE_KEY (for analytics). Optional: API_KEYS. Non-secret env (e.g. WRAITH_LLM_PROVIDER, HF_MODEL_ID) are in fly.toml [env].

### 4.3 Communication

- **With frontend:** Accepts HTTPS requests from origins listed in ALLOWED_ORIGINS (e.g. https://wraith-strategies.vercel.app, preview URLs, and http://localhost:3000 for local dev).
- **With Supabase:** Uses SUPABASE_URL and SUPABASE_SERVICE_KEY to write analytics data via the backend Supabase client.
- **With HuggingFace:** Uses HF_TOKEN and model config (HF_MODEL_ID, HF_MODEL_FALLBACKS) to call the HuggingFace Inference API.

### 4.4 Updating the Backend

1. Make local code changes in the backend (or repo).
2. Commit and push to GitHub.
3. Deploy to Fly.io: run `fly deploy --dockerfile Dockerfile.flyio --app wraith-api` from the backend directory (or from repo root with --config backend/fly.toml and --dockerfile backend/Dockerfile.flyio). Use `flyctl` if that is the installed CLI name.
4. Secrets (HF_TOKEN, ALLOWED_ORIGINS, SUPABASE_URL, SUPABASE_SERVICE_KEY) are not overwritten by deploy; update them only with `fly secrets set` when needed.

Note: The CI workflow builds and pushes Docker images to GHCR on push to main; it does not run fly deploy. Backend deployment to Fly.io is manual unless you add a deploy step to the workflow.

---

## 5. Operational Commands

Commands are grouped by service. Run Fly.io commands from a machine with the Fly CLI installed and authenticated.

### 5.1 Fly.io Commands

| Command | Description |
|---------|--------------|
| fly auth login | Authenticate with Fly.io (opens browser). |
| fly deploy --dockerfile Dockerfile.flyio --app wraith-api | Build and deploy the backend. Run from the backend directory; or from repo root with --config backend/fly.toml and dockerfile backend/Dockerfile.flyio. |
| fly status -a wraith-api | Show app status and machine state. |
| fly logs -a wraith-api | Stream application logs. |
| fly releases list -a wraith-api | List deployments/releases. |
| fly releases rollback v&lt;N&gt; -a wraith-api | Roll back to a previous release version. |
| fly secrets list -a wraith-api | List secret names (values are hidden). |
| fly ssh console -a wraith-api | Open an SSH console on a machine. |
| fly scale count 1 -a wraith-api | Set number of machines (e.g. 1 for always-on). |
| fly scale memory 2048 -a wraith-api | Set memory per machine (MB). |

Use `flyctl` instead of `fly` if your installation uses the flyctl binary.

### 5.2 Vercel Commands

| Command | Description |
|---------|--------------|
| vercel | Deploy from current directory (preview). Run from frontend directory. |
| vercel --prod | Deploy to production. |
| vercel env pull | Pull environment variables to .env.local. |
| vercel logs &lt;deployment-url&gt; | View logs for a deployment (if supported by your plan). |

Dashboard: use Deployments to see build status and logs, Environment Variables to manage vars, and the deployment menu to Redeploy or Promote to Production.

### 5.3 Supabase Commands

| Command | Description |
|---------|--------------|
| supabase db push | Apply migrations to the linked remote project. |
| supabase migration up | Run pending migrations (local or remote depending on config). |
| supabase functions deploy ingest-events | Deploy the ingest-events Edge Function. |
| supabase status | Show status of local Supabase (if using local dev). |

Dashboard: Table Editor (inspect data), SQL Editor (run queries and migrations), Edge Functions (logs and config), Settings → API (project URL and anon/service keys).

**Useful SQL (run in SQL Editor or via backend with service role):**

- Refresh materialized views: `SELECT analytics.refresh_all_views();`
- Pipeline health (last 24 hours): `SELECT * FROM analytics.get_pipeline_health(24);`
- Retention cleanup: `SELECT * FROM analytics.cleanup_old_data();`

See docs/SUPABASE_ANALYTICS.md for more queries and maintenance procedures.

---

## 6. Monitoring and Health Checks

### 6.1 Frontend

- **Availability:** Open the production URL (e.g. https://wraith-strategies.vercel.app or your custom domain) and confirm the app loads.
- **Build status:** Vercel Dashboard → project → Deployments: check that the latest deployment succeeded and view build logs if needed.

### 6.2 Backend

- **Health:** GET https://wraith-api.fly.dev/health  
  Returns status (healthy / degraded / unhealthy), LLM healthy/loaded/active_model, and version.
- **LLM status:** GET https://wraith-api.fly.dev/health/llm  
  Returns provider status and active model.
- **Analytics connection:** GET https://wraith-api.fly.dev/health/analytics  
  Returns analytics_enabled, client_configured, supabase_connection_ok, and any error message.
- **Logs:** `fly logs -a wraith-api` to inspect runtime errors, rate limiting, or LLM timeouts.

### 6.3 Database (Supabase)

- **Connectivity:** In Supabase Dashboard → Database, run a simple query (e.g. SELECT 1 or SELECT * FROM analytics.daily_metrics LIMIT 1).
- **Analytics data:** Table Editor → analytics.events (and other tables) to confirm recent rows. Edge Function logs for ingest-events to verify ingestion.

### 6.4 Identifying Issues

- **Frontend:** Browser DevTools → Console and Network. Check for failed requests to the backend (NEXT_PUBLIC_API_URL) or to the Supabase Edge Function (ingest-events). CORS errors suggest ALLOWED_ORIGINS on the backend or CORS config on the Edge Function.
- **Backend:** Fly.io logs for 5xx errors, rate-limit responses, or HuggingFace timeouts. Health endpoints above for LLM and Supabase connectivity.
- **Supabase:** Edge Function logs for ingest-events (validation or insert errors). Database logs for slow queries or connection limits. Ensure RLS and schema exposure match how the backend and Edge Function access tables.

---

## 7. Cost Analysis

### 7.1 Vercel

- **Tier:** Hobby is typically $0. Limits apply (bandwidth, serverless execution, etc.). See https://vercel.com/pricing.

### 7.2 Fly.io

- **Current config:** shared-cpu-1x, 1024 MB RAM, single machine, auto_stop/auto_start. Approximate cost: about $5.92/month (see docs/PHASE3_DEPLOYMENT_EXECUTION.md and docs/DEPLOYMENT_GUIDE_OPTION_C.md).
- **Scaling:** Increasing memory (e.g. fly scale memory 2048) or machine count increases cost. Check https://fly.io/docs/about/pricing/.

### 7.3 Supabase

- **Usage:** Free tier covers typical analytics usage (database size, Edge Function invocations). No Supabase Auth in use. See https://supabase.com/pricing for limits and paid tiers.

### 7.4 HuggingFace (LLM)

- **Model:** Primary Qwen/Qwen3-235B-A22B-Instruct-2507:scaleway; fallbacks Qwen/Qwen3-Next-80B-A3B-Instruct:deepinfra, meta-llama/Llama-3.3-70B-Instruct:together (see backend/fly.toml and .env.example).
- **Cost:** Pay-per-use; on the order of ~$0.0006 per LLM call. Multiple calls per analysis (parse, disambiguate, explain, etc.); example: ~6 calls per analysis, 3000 analyses/month ≈ $10.80/month (docs/DEPLOYMENT_GUIDE_OPTION_C.md).

### 7.5 End-to-End Summary

| Component | Service | Estimated monthly cost |
|-----------|---------|------------------------|
| Frontend | Vercel Hobby | $0 |
| Backend | Fly.io (1 GB) | ~$5.92 |
| LLM | HuggingFace (e.g. 3000 analyses) | ~$10.80 |
| Database/Analytics | Supabase Free | $0 |
| **Total** | | **~$16.72** |

User-related cost is dominated by LLM usage; increase in analyses or refinements will increase HuggingFace cost.

---

## 8. Maintenance and Future Updates

### 8.1 Updating Dependencies

- **Frontend:** In frontend directory: `npm update`, `npm audit` (fix high/critical where possible). Keep Next.js and other key deps within supported versions.
- **Backend:** In backend directory: update requirements (e.g. requirements-cloud.txt), run pip-audit or similar for security. Keep FastAPI, uvicorn, httpx, and Supabase client within supported versions.

### 8.2 Scaling

- **Backend:** Increase memory: `fly scale memory 2048 -a wraith-api`. Multiple machines: `fly scale count 2 -a wraith-api`. Consider multiple regions if you need lower latency in other geos.
- **Database:** Use Supabase connection pooler for more connections; use read replicas for heavy analytics queries if available. Refresh materialized views on a schedule (e.g. cron or scheduled job calling `SELECT analytics.refresh_all_views();` every 15 minutes).

### 8.3 Traffic and Stability

- **Rate limits:** Documented in backend/fly.toml (RATE_LIMIT_STORAGE, RATE_LIMIT_DEFAULT, RATE_LIMIT_ANALYZE, RATE_LIMIT_HEALTH). Adjust if you need higher or lower limits.
- **Health and restarts:** Fly.io health checks and auto_restart help keep the app running. Consider external monitoring or alerts on GET /health (e.g. status unhealthy or repeated 5xx).
- **Retention:** Run `SELECT * FROM analytics.cleanup_old_data();` periodically (e.g. daily) to enforce retention (see docs/SUPABASE_ANALYTICS.md).

### 8.4 Best Practices

- Do not commit .env or secrets; use Fly.io secrets and Vercel environment variables.
- Rotate HF_TOKEN and Supabase service_role key periodically.
- Keep ALLOWED_ORIGINS minimal (only your frontend origins).
- Run CI (and optionally E2E) before deploying; run backend and frontend tests locally when changing code.
- Document any new environment variables in .env.example and in this document.

---

## Related Documentation

- **Vercel and Supabase deployment:** docs/VERCEL_AND_SUPABASE_DEPLOYMENT.md  
- **Fly.io deployment execution:** docs/PHASE3_DEPLOYMENT_EXECUTION.md  
- **Option C deployment guide:** docs/DEPLOYMENT_GUIDE_OPTION_C.md  
- **Supabase analytics (schema, queries, maintenance):** docs/SUPABASE_ANALYTICS.md  
- **Deployment readiness and evaluation:** docs/DEPLOYMENT_READINESS_EVALUATION.md  

Configuration files: backend/fly.toml, frontend/vercel.json, .env.example. CI: .github/workflows/ci.yml.
