# Deployment

How the live site is set up, how to update it and how to check that it works. The settings themselves are in `backend/fly.toml` and `frontend/vercel.json`.

| Part | Where | Address |
|------|-------|---------|
| Website (Next.js) | Vercel, region `arn1` | <https://wraith-strategies.vercel.app> |
| API (FastAPI) | Fly.io, app `wraith-api`, Stockholm, one small machine with 1 GB of memory | <https://wraith-api.fly.dev> |
| Language model | Hugging Face router, served by DeepInfra | called by the API only |
| Usage statistics (optional) | Supabase | written by the website through an Edge Function |

```mermaid
flowchart LR
  Browser -->|page| Vercel[Website on Vercel]
  Browser -->|scenario text| Fly[API on Fly.io]
  Fly -->|scenario text| HF[Hosted language model]
  Browser -->|usage events, no scenario text| Supabase
```

The solved examples at `/examples` are part of the website and work without the API.

## Update the website

A push to `master` makes Vercel build and publish the site. Other branches and pull requests get a preview address. To go back, open the project in the Vercel dashboard and promote an older deployment.

| Variable in Vercel | Needed | Purpose |
|--------------------|--------|---------|
| `NEXT_PUBLIC_API_URL` | yes | Address of the API |
| `NEXT_PUBLIC_ANALYTICS_ENABLED` | no | Switches usage statistics on |
| `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY` | no | Where usage statistics go |

Everything that starts with `NEXT_PUBLIC_` can be read by anyone who opens the site.

## Update the API

The API is published by hand. A push to GitHub does not change it.

```bash
cd backend
fly deploy
```

Secrets survive a deploy. Set them only when they change:

```bash
fly secrets set HF_TOKEN=... ALLOWED_ORIGINS=https://wraith-strategies.vercel.app -a wraith-api
```

| Secret | Needed | Purpose |
|--------|--------|---------|
| `HF_TOKEN` | yes | Access to the hosted language model |
| `ALLOWED_ORIGINS` | yes | Websites that may call the API from a browser, separated by commas |
| `API_KEYS` | no | Keys for routes other than `/analyze` and `/health`. Without keys those routes stay closed. |
| `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` | no | Read only by the check at `/health/analytics` |

The models, time limits, rate limits and the daily limit on AI requests are plain settings in `backend/fly.toml`.

To go back to an earlier version, find its image and publish it again:

```bash
fly releases --image -a wraith-api
fly deploy --image <image from the list> -a wraith-api
```

## Check that it works

| Check | What it tells you |
|-------|-------------------|
| <https://wraith-api.fly.dev/health/live> | The server answers. Fly calls this every 30 seconds. It never calls the language model. |
| <https://wraith-api.fly.dev/health> | Whether the language model answered lately, and the last error if it did not |
| `fly status -a wraith-api` | State of the machine |
| `fly logs -a wraith-api` | Errors and rate limits as they happen |

If the site loads but an analysis fails, look at `/health` first. `402 Payment Required` means that the Hugging Face credits are used up. An error about CORS in the browser console means that the address of the website is missing from `ALLOWED_ORIGINS`.

## Costs

The main costs are the machine on Fly.io, which runs all the time, and the calls to the language model. `HF_DAILY_REQUEST_LIMIT` in `backend/fly.toml` limits the number of calls per day. Current prices: [Fly.io](https://fly.io/docs/about/pricing/), [Hugging Face](https://huggingface.co/docs/inference-providers/pricing), [Vercel](https://vercel.com/pricing), [Supabase](https://supabase.com/pricing).

## Usage statistics

The tables and functions are in `supabase/migrations`, and the function that receives events is in `supabase/functions/ingest-events`. Apply changes with the Supabase CLI:

```bash
supabase db push
supabase functions deploy ingest-events
```

`SELECT * FROM analytics.cleanup_old_data();` removes old rows. Nothing in this repository runs it on a schedule. What the events contain is described in [SECURITY.md](./SECURITY.md).

## Tests on GitHub

`.github/workflows/ci.yml` runs the backend and frontend tests, browser tests and a security scan on every pull request and every push to `master`. A push to `master` also builds Docker images. The job named `deploy` only prints a message.

## Docker on your own machine

`docker compose up --build` starts the API on port 8000 and the website on port 3000. It needs a `.env` file, see `.env.example`. `docker-compose.prod.yml` is a second setup for a machine that runs a local model on its own graphics card. The live site does not use it.
