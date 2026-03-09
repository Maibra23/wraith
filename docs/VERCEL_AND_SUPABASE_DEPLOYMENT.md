# Vercel Project Rename and Supabase Integration

## Pre-Deployment Checklist

Before proceeding with deployment, verify:

- [ ] All tests pass (`npm test` in frontend, `pytest` in backend)
- [ ] No sensitive data in committed files (check `.env` is in `.gitignore`)
- [ ] Supabase migrations are applied
- [ ] HuggingFace token is valid and has quota
- [ ] Backend health check passes locally

## 1. Renaming the frontend on Vercel

Yes. You can change the default Vercel URL so it is no longer `frontend-96dvdmbse-maibra23s-projects.vercel.app`.

### Option A: Rename the project (recommended)

1. Open the [Vercel Dashboard](https://vercel.com/dashboard).
2. Open the project that is currently named something like "frontend".
3. Go to **Settings** → **General**.
4. Find **Project Name** and change it (e.g. to `wraith` or `wraith-app`).
5. Save.

After the next deployment, the default URL will be:

- `https://<new-project-name>-<team-or-username>.vercel.app`

Example: if you rename to `wraith`, you get something like `wraith-maibra23s-projects.vercel.app` (exact format depends on your team/account).

The old URL may redirect for a while but should not be relied on; use the new one.

### Option B: Add a custom domain

1. In the same project: **Settings** → **Domains**.
2. Add a domain (e.g. `app.yourdomain.com`).
3. Follow Vercel’s DNS instructions.
4. Use that domain as the main URL; the `*.vercel.app` name matters less.

You can do both: rename the project and add a custom domain.

---

## 2. Integrate Supabase into the deployment (all at once)

Supabase is used for **analytics and diagnostics only**. These steps get it working for both frontend (Vercel) and backend (e.g. Fly.io) in one go.

### Prerequisites

- Supabase project already created (e.g. project ID `dfcdhlmrwsmwicckbirq`).
- Migrations applied and Edge Function `ingest-events` deployed (see `docs/SUPABASE_ANALYTICS.md` if not done).

### Step 1: Get Supabase keys

1. Go to [Supabase Dashboard](https://supabase.com/dashboard) → your project.
2. **Settings** (gear) → **API**.
3. Copy:
   - **Project URL** (e.g. `https://dfcdhlmrwsmwicckbirq.supabase.co`).
   - **anon public** key (for frontend).
   - **service_role** key (for backend and Edge Function; keep secret).

### Step 2: Vercel (frontend) – Environment variables

1. Vercel Dashboard → your **frontend** project.
2. **Settings** → **Environment Variables**.
3. Add these for **Production** (and optionally Preview/Development if you want analytics there too):

| Name | Value | Notes |
|------|--------|--------|
| `NEXT_PUBLIC_SUPABASE_URL` | `https://YOUR_PROJECT_REF.supabase.co` | Project URL from Step 1 |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | `eyJ...` (anon key) | Public key from Step 1 |

4. Ensure any other deployment vars are set (e.g. `NEXT_PUBLIC_API_URL` pointing to your backend).
5. Save and **redeploy** the project (Deployments → ⋮ on latest → Redeploy) so the new env vars are used.

After this, the frontend will send analytics events to your Supabase Edge Function.

### Step 3: Backend (e.g. Fly.io) – Environment variables

If your backend is deployed on Fly.io (or similar):

1. Open the backend app in Fly.io (or your host’s dashboard).
2. Set **secrets** (or env vars):

| Name | Value | Notes |
|------|--------|--------|
| `SUPABASE_URL` | `https://YOUR_PROJECT_REF.supabase.co` | Same as frontend |
| `SUPABASE_SERVICE_KEY` | `eyJ...` (service_role key) | From Step 1; keep secret |

On Fly.io:

```bash
fly secrets set SUPABASE_URL="https://dfcdhlmrwsmwicckbirq.supabase.co"
fly secrets set SUPABASE_SERVICE_KEY="your-service-role-key-here"
```

3. Redeploy the backend so it picks up the new secrets.

### Step 4: Supabase Edge Function (ingest-events)

The Edge Function needs the same URL and service role key so it can write to the database.

1. Supabase Dashboard → **Edge Functions** → `ingest-events`.
2. **Settings** or **Secrets** for the function.
3. Ensure:
   - `SUPABASE_URL` = your project URL.
   - `SUPABASE_SERVICE_ROLE_KEY` = your service_role key.

(Supabase often injects these automatically for Edge Functions; if ingest-events already works locally or in another env, you may only need to confirm they are set.)

### Step 5: CORS / allowed origins

- **Backend:** Add your Vercel URL to `ALLOWED_ORIGINS` (e.g. `https://wraith-maibra23s-projects.vercel.app` or your custom domain).
- **Supabase:** The `ingest-events` function already uses shared CORS; ensure your frontend origin is allowed if you added strict allowlists.

### Step 6: Verify

1. **Backend Supabase connection:** `GET https://wraith-api.fly.dev/health/analytics` should return `client_configured: true` and `supabase_connection_ok: true`.
2. Open the deployed frontend and use the app (submit a scenario, open results, etc.).
3. In Supabase: **Table Editor** → `analytics.events` (or your events table) and confirm new rows appear.
4. Optional: check Edge Function logs in Supabase for `ingest-events` to confirm requests and no errors.

---

## Summary

| Where | Variables | Status |
|--------|-----------|--------|
| **Vercel (frontend)** | `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `NEXT_PUBLIC_ANALYTICS_ENABLED` | Configured |
| **Backend (Fly.io)** | `SUPABASE_URL`, `ANALYTICS_ENABLED`, `ALLOWED_ORIGINS` | Configured |
| **Supabase Edge Function** | `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` (auto-set) | Active |

Vercel project renamed to `wraith-strategies`. Production URLs: `https://wraith-strategies.vercel.app` (primary), `https://wraith-strategies-maibra23s-projects.vercel.app`

Note: `SUPABASE_SERVICE_KEY` (service_role key) must be set manually in Fly.io once retrieved from Supabase Dashboard -> Settings -> API -> service_role key:
```bash
flyctl secrets set SUPABASE_SERVICE_KEY="<service_role_key>" -a wraith-api
```

---

## Post-Deployment Verification

After deployment, verify everything works:

1. **Health checks:**
   - Backend: `curl https://wraith-api.fly.dev/health`
   - Frontend: Visit the deployed URL

2. **End-to-end test:**
   - Submit a test scenario
   - Verify results display correctly
   - Check visualizations render

3. **Analytics verification:**
   - Check Supabase Table Editor for new events
   - Verify Edge Function logs show no errors

---

## Rollback Procedure

If issues occur after deployment:

**Backend (Fly.io):**
```bash
fly releases -a wraith-api
fly releases rollback <version> -a wraith-api
```

**Frontend (Vercel):**
1. Go to Deployments in Vercel Dashboard
2. Find the previous successful deployment
3. Click ⋮ → Promote to Production

See `docs/PHASE3_DEPLOYMENT_EXECUTION.md` for detailed rollback procedures.

---

## Security Considerations

- Never commit `.env` files with real credentials
- Use Fly.io secrets for sensitive values, not environment variables
- Rotate API keys periodically
- Enable Vercel deployment protection for preview deployments
- Review CORS settings match only your domains
