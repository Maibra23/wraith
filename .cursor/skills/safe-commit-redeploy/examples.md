# Safe Commit and Redeploy — Examples

Concrete run-throughs and a full output block for the agent to follow.

---

## Example 1: Frontend-only change

**Scenario**: Changes under `frontend/` (e.g. a React component or Next.js page).

**Steps**:
1. Create branch, e.g. `feature/update-description`
2. Stage `frontend/` (or specific files): `git add frontend/...`
3. Commit using Wraith commit style (imperative subject, no feat:/fix: prefix)
4. Push: `git push origin feature/update-description`
5. No `fly deploy`. Vercel deploys on PR or on merge to main (if connected).

**Output snippet**:
- Deployment platform detected: Hybrid (Vercel + Fly.io).
- Components affected: frontend.
- Git: branch feature/update-description created, committed, pushed.
- Deployment: Vercel (on merge/PR).
- Verification: Frontend URL and API connectivity.

---

## Example 2: Backend-only change

**Scenario**: Changes under `backend/` (e.g. API route or FastAPI endpoint).

**Steps**:
1. Create branch, stage `backend/` (or relevant files), commit (Wraith style), push.
2. Optional: run `fly deploy --dockerfile Dockerfile.flyio` from `backend/` for immediate backend deploy.
3. CI runs backend-tests on push/PR.

**Output snippet**:
- Components affected: backend.
- Deployment: Fly.io (run `fly deploy` from backend/ if deploying now).
- Verification: Fly logs, `/health` endpoint.

---

## Example 3: Hybrid (frontend + backend)

**Scenario**: Changes in both `frontend/` and `backend/`.

**Steps**:
1. Create branch, stage both areas (or specific files), single commit or logical commits, push.
2. Vercel handles frontend on merge/PR; run `fly deploy` from `backend/` for backend if deploying now.

**Output snippet**:
- Components affected: frontend, backend.
- Deployment: Vercel + Fly.io.
- Verification: Both frontend URL and backend `/health`; Vercel dashboard and Fly logs.

---

## Example 4: Config / infra (no schema change)

**Scenario**: `.env` or config only, or Supabase config/migrations that are already reviewed.

**Steps**:
1. Create branch, stage only relevant config files, commit (Wraith style), push.
2. Verify compatibility with dependent services (Supabase, env vars).
3. Do not deploy database schema changes without migration review.

**Output snippet**:
- Components affected: infrastructure/config.
- Verify Supabase and env compatibility; no deployment of DB schema without migration review.
- Deployment: Vercel/Fly as needed for app config; no Supabase schema change without review.

---

## Full output behavior block (template)

Use this structure when the skill runs. Fill in the bracketed parts from the actual run.

```
Deployment platform detected: [e.g. Hybrid (Vercel + Fly.io + Supabase)].

Components affected: [frontend | backend | frontend, backend | infrastructure/config].

Git actions performed:
- Branch: [e.g. feature/update-description] created.
- Files staged: [summary of paths or areas].
- Commit: [one-line summary of message].
- Pushed to origin.

Deployment triggered:
- [Vercel: on merge/PR] and/or [Fly.io: fly deploy run from backend/ or pending].
- [Any manual step or “CI will build images on merge to main.”]

Deployment verification result:
- [Frontend URL checked | to be verified after merge.]
- [Backend /health or Fly logs | to be verified after deploy.]
- [Supabase/other: status or “N/A”.]
```

**Concrete example (hybrid change)**:

```
Deployment platform detected: Hybrid (Vercel + Fly.io + Supabase).

Components affected: frontend, backend.

Git actions performed:
- Branch: feature/analyze-ux-tweaks created.
- Files staged: frontend/src/app/results/, backend/src/api/analyze.py.
- Commit: Update results layout and analyze response handling for clearer UX.
- Pushed to origin.

Deployment triggered:
- Vercel: will deploy on merge to main or on PR preview.
- Fly.io: run `cd backend && fly deploy --dockerfile Dockerfile.flyio` for immediate backend deploy.

Deployment verification result:
- After merge: confirm frontend URL loads and API calls succeed.
- After fly deploy: confirm Fly app wraith-api is running and /health returns 200; check fly logs if needed.
- Supabase: N/A for this change.
```
