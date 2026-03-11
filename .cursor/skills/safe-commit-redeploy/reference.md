# Safe Commit and Redeploy — Project Reference (Wraith)

Project-specific deployment layout, CI behavior, commit style, and verification notes for the Wraith repository.

## Deployment layout for this repo

| Component | Location | Detection |
|-----------|----------|-----------|
| **Frontend** | `frontend/` | `frontend/vercel.json`, `frontend/next.config.js` → Vercel |
| **Backend** | `backend/` | `backend/fly.toml`, `backend/Dockerfile.flyio` → Fly.io (app name: `wraith-api`) |
| **Database / services** | `supabase/` | `supabase/config.toml`, `supabase/migrations/`, `supabase/functions/` |

- **Fly.io deploy**: From `backend/` directory run `fly deploy --dockerfile Dockerfile.flyio` (or equivalent; see comment in `backend/fly.toml`). Ensure the backend service starts successfully.
- **Supabase**: No separate “deploy” step in this repo; migrations are applied via Supabase tooling. Do not change database schema without migration review.

## CI behavior

- **Triggers**: Push to `main`, `master`, or `develop`; pull_request to `main` or `master`.
- **Sequence**: Backend tests (`backend/`), frontend tests and build (`frontend/`), E2E tests (Playwright), security scan. On push to `main` (or `master`) only: build Docker images (backend + frontend), then deploy job (deploy step is currently a placeholder).
- **Implication**: Merging to main runs CI and builds images. Actual Vercel and Fly.io production deploys are typically via Vercel integration and manual or separate `fly deploy`; the workflow does not run Vercel/Fly deploy steps itself.

## Commit message style

This repo uses the **wraith-commit-style** skill. Use it for all commit messages produced by this skill: imperative subject, optional bullet body, no conventional prefixes (no `feat:`, `fix:`). See the wraith-commit-style skill for wording and examples.

## Environment and verification

- **Frontend**: `NEXT_PUBLIC_API_URL`; Supabase-related vars may appear in CI build-args (e.g. `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`).
- **Backend (Fly.io)**: Secrets set via `fly secrets` (e.g. `HF_TOKEN`, `ALLOWED_ORIGINS`). Health check path: `/health` (see `backend/fly.toml`).
- **Verification**: Frontend URL loads; backend `/health` responds; Supabase connection if used at runtime. Check Vercel dashboard, Fly.io logs, and Supabase status as applicable.

## Safety

- Do not overwrite environment variables.
- Do not change database schema without migration review.
- Do not trigger or imply deployment that bypasses CI (e.g. do not push to main in a way that skips or ignores failing tests).
