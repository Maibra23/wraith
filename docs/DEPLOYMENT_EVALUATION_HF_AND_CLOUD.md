# Deployment Evaluation: Hugging Face and Cloud Options for Wraith

This document evaluates whether the Wraith web application can be deployed using Hugging Face cloud models and infrastructure, and compares options (including Google Cloud and others) for cost-efficient, scalable MVP deployment.

---

## 1. Current Tech Stack and Architecture

### Summary Table

| Layer | Technology |
|-------|------------|
| Backend | Python 3.10+, FastAPI, Pydantic |
| LLM | llama-cpp-python with Qwen3 GGUF models (local inference, GPU/CPU fallback) |
| Storage | In-memory (SessionStore, cache); Redis optional |
| Frontend | Next.js (App Router), React 19, TypeScript, Tailwind |
| Charts | Recharts |
| Animations | Framer Motion |
| Testing | pytest, Playwright |
| Containerization | Docker, docker-compose (hybrid: backend native for GPU, rest in Docker) |

### Components That Must Run as Separate Services

- **Backend (FastAPI)** – Must be a separate process: handles /analyze, /refine, health, rate limiting, session store, cache. Cannot be merged into the frontend.
- **LLM inference** – Can be either:
  - **Same process as backend** (current: LocalLLMProvider in-process with llama-cpp-python), or
  - **Separate service** (e.g. Hugging Face Inference Endpoint, Vertex AI): backend calls it via HTTP. Your codebase already uses an abstract LLMBase (complete, complete_json, stream), so a remote provider is a clean fit.
- **Frontend (Next.js)** – Separate from backend; can be static/SSR on Vercel, Cloud Storage + CDN, or in a container (e.g. HF Space, Fly.io).
- **Redis** – Optional but recommended for production (rate limit + session storage). Can be same host or managed (e.g. Upstash, Redis Cloud).
- **Supabase** – External; used for analytics (and possibly ingest). No need to “deploy” it; only env vars (NEXT_PUBLIC_SUPABASE_*, SUPABASE_URL, SUPABASE_SERVICE_KEY) must be set wherever frontend and backend run.

### What Can Run in a Single Container

- **Frontend + Backend in one container** – Technically possible (e.g. serve Next.js and run uvicorn in the same image). Not recommended for scaling (you scale both together) and complicates resource limits. Acceptable for a single-instance demo (e.g. HF Space).
- **Backend + LLM in one process** – Current design. For cloud, you can keep this only if you run a GPU container with llama-cpp-python and GGUF (e.g. RunPod, Modal); HF Spaces/Inference do not run your GGUF binary.

### Should LLM Inference Be Separate from the Backend API?

- **Keep combined** – Simpler ops, no network hop, good if you deploy your own GPU box (e.g. RunPod, Modal with GGUF).
- **Separate** – Better for HF: backend stays small and stateless; you use HF Inference Endpoints or Serverless API. Backend then needs a new **HuggingFace provider** implementing LLMBase (your codebase currently has only LocalLLMProvider; model_registry has HF model IDs but no HF client implementation).

**Conclusion:** Your architecture supports both. For Hugging Face–centric deployment, separating LLM (HF endpoint) from backend (any PaaS) is the natural and feasible approach.

---

## 2. Hugging Face as a Deployment Platform

### Option A — Hugging Face Spaces

**Idea:** Host frontend + backend in one Space (e.g. Docker Space), connect to a hosted model endpoint.

**Feasibility:**

- **Frontend + Backend in one container:** Yes. You can build a single Docker image that runs Next.js (e.g. `next start`) and FastAPI (uvicorn) behind a simple reverse proxy or two ports. Space exposes one public URL.
- **Connect to hosted model:** Backend would call HF Inference Endpoints or Serverless API (see Option B/C). So the Space runs no GPU; it only needs CPU and memory for the app.
- **GPU in the Space:** You can add GPU hardware to the Space (e.g. T4). Then you would need to run your own inference code (e.g. llama-cpp-python + GGUF) inside that same container. HF Spaces do not support arbitrary GGUF loading out of the box; you’d be maintaining a custom GPU Docker image and model download. Possible but heavier.

**Limitations:**

- **Sleep/cold start:** Free and some paid Spaces spin down after inactivity. First request after idle can take 30–60+ seconds (booting container + optionally loading model). Bad for “first click” UX unless you use a paid “always on” or similar.
- **Container limits:** CPU/memory limits per Space; large Next.js + FastAPI + optional model in one container can hit limits.
- **Single instance:** Not designed for multi-instance autoscaling; one Space = one container (or a few replicas depending on plan).
- **Best for:** Demos, portfolios, internal tools. Possible for a very low-traffic MVP if you accept cold starts and use a small backend + remote HF model.

### Option B — Hugging Face Inference Endpoints

**Idea:** Deploy the LLM as a managed inference service; keep backend (and frontend) elsewhere.

**Feasibility:**

- **Model format:** Inference Endpoints serve **Hugging Face Transformers models** (e.g. Qwen2.5-7B-Instruct), not GGUF/llama-cpp. So you would **switch** from Qwen3-4B/8B GGUF to a HF-hosted model (e.g. Qwen2.5-7B). Your prompts and JSON extraction would stay; only the model and possibly response format (e.g. no <think> tags) may differ.
- **Backend:** Runs anywhere (Fly.io, Cloud Run, Render, etc.). Backend gets a new provider that implements LLMBase and calls your Inference Endpoint (REST or OpenAI-compatible). Your existing pipeline (parse → classify → solve → explain → payoff extraction) stays; it just uses the new provider.
- **No GPU on backend:** Backend stays small and cheap (CPU-only).

**Limitations:**

- **GPU memory/cost:** You pick instance type (e.g. T4, L4, A10). Model size and concurrency dictate whether you need 1x or more GPUs. Scaling to zero possible but causes cold starts.
- **Not GGUF:** You cannot run your current Qwen3 GGUF binary on Inference Endpoints. You use HF’s supported models (Qwen2.5, Llama, etc.).
- **Rate limits / capacity:** Per-endpoint limits; at 200 users/month you are well within.

### Option C — Hugging Face Serverless Inference API

**Idea:** Use pre-hosted models via the public HF Serverless API (router.huggingface.co / inference API); no infrastructure to manage.

**Feasibility:**

- **Backend:** Same as Option B: backend uses a new “HF Serverless” provider that calls the API with HF_TOKEN. Your verify_hf_token.py already targets this (whoami + serverless inference permission).
- **Models:** You choose from supported models (e.g. Qwen2.5-7B). No GGUF; no custom binaries.
- **No GPU/infra management:** No endpoints to deploy; you pay per token or per request (depending on plan).

**Limitations:**

- **Cold start / latency:** Serverless can have higher and more variable latency than a dedicated Inference Endpoint, especially on free tier or low usage.
- **Rate limits:** Stricter on free/serverless; Pro improves this. For 200 users/month usually fine.
- **No guarantee your exact model is available:** You depend on HF’s catalog (Qwen2.5, Llama, etc.), not your local GGUF.

**Conclusion:** All three HF options are **feasible** for your app **if** you accept using a Hugging Face–hosted model (Transformers) instead of local GGUF. Option A (Space) is feasible for an all-in-one demo with cold-start caveats. Option B (Inference Endpoints) gives predictable latency and control. Option C (Serverless) is simplest operationally but with less control and potentially higher/variable latency.

---

## 3. Cost Estimates with Hugging Face (HF Pro Assumed)

Rough list prices (verify on huggingface.co/pricing):

- **T4 GPU:** ~\$0.50–0.60/hour  
- **L4 GPU:** ~\$0.70–1.00/hour  
- **A10 GPU:** ~\$1.00–1.20/hour  

**Inference Endpoints:**

- You pay for endpoint uptime (or scale-to-zero + cold start). Example: T4 24/7 ≈ \$0.55 * 24 * 30 ≈ **\$396/month**. Scale-to-zero when idle reduces cost but adds cold starts.
- **200 users/month:** If each user does ~5 analyses and each analysis uses ~4–8 LLM calls, that’s on the order of 4k–16k inference calls. At serverless pricing (pay per token), this is often **tens of dollars per month** (e.g. \$20–80 depending on model and token count). So **Serverless is usually cheaper than a 24/7 T4** for 200 users.

**Idle time:**

- Endpoints: Idle = you still pay if the instance is on. Scale-to-zero = no pay when idle but cold start on first request.
- Serverless: You pay only when requests run; no idle cost.

**Verdict:** For ~200 users/month, **HF Serverless (Option C) or a small Inference Endpoint with scale-to-zero** is more cost-effective than a 24/7 T4. HF is viable for production at that scale, not only demos, as long as you accept HF’s models and latency profile.

---

## 4. Google Cloud with \$300 Credits (90 Days)

**Suggested layout:**

- **Frontend:** Next.js on Cloud Storage + CDN (or Vercel).
- **Backend:** FastAPI on **Cloud Run** (no GPU).
- **LLM:** **Vertex AI** (or GKE with GPU) for inference.

**Reality check:**

- **Vertex AI Endpoint:** You deploy a model (e.g. Qwen2.5-7B or similar) on a GPU (e.g. T4). Pricing is per hour for the node + per prediction. \$300 over 90 days ≈ \$3.33/day. A T4 on Vertex can be ~\$0.35–0.50/hour; 8 hours/day ≈ \$2.80–4/day just for GPU. So **\$300 can cover light usage** (e.g. a few hours of GPU per day or scale-to-zero with limited requests).
- **Qwen2.5-14B:** Larger than your current 4B/8B; needs more VRAM (e.g. T4 16GB can run 7B comfortably; 14B may need larger GPU or quantization). Vertex supports custom containers, so you could run GGUF there if you build the image.
- **Cold start:** Vertex endpoints can scale to zero; first request after idle has cold start (model load).
- **Backend (Cloud Run):** Very low cost at 200 users/month; well within \$300.

**Conclusion:** \$300 is **enough for an MVP** with careful use (scale-to-zero, limit GPU hours). You must monitor credit burn; set budget alerts.

---

## 5. Comparison Table

| Platform | Pros | Cons | Estimated cost (200 users/mo) |
|----------|-----|------|--------------------------------|
| **HF Spaces** | Single deployment, good for demos | Cold start, single instance, no autoscale | Free–low (paid GPU if you keep model in Space) |
| **HF Inference Endpoints** | Managed GPU, known model, stable latency | Not GGUF; you use HF models; 24/7 = \$300+ | \$0 (scale-to-zero) to \$400+ (24/7 T4) |
| **HF Serverless API** | No infra, pay per use, simple | Variable latency, rate limits, HF models only | ~\$20–80 |
| **Google Cloud (Vertex + Cloud Run)** | \$300 credits, full control, can run custom/GGUF | Setup and ops; credits expire in 90 days | \$0 out of pocket if under \$300 |
| **Fly.io** | Simple app deploy, global, good DX | GPU still limited/expensive; you’d pair with HF or other for LLM | App: ~\$5–20; LLM: separate (e.g. HF) |
| **Render** | Easy web services | No GPU; use for backend only; LLM elsewhere | Backend ~\$7–25; LLM: HF/other |
| **Modal / RunPod** | Run your GGUF + llama-cpp on GPU; pay per use | You manage container and model; not “managed LLM” | GPU per-second; ~\$50–150 for light use |

**Rough comparison:**

- **Deployment complexity:** HF Serverless &lt; HF Spaces &lt; HF Endpoints &lt; GCP &lt; Modal/RunPod (you build images).
- **Cost at 200 users:** Serverless or scale-to-zero Endpoint &lt; GCP with credits &lt; 24/7 Endpoint.
- **Scaling:** Cloud Run / Fly.io / Render scale app layer; HF scales inference; GCP scales both with config.
- **GPU availability:** HF and GCP have GPUs; Fly/Render typically don’t (you use HF or similar for LLM).
- **Latency:** Dedicated Endpoint or self-hosted GPU &lt; Serverless; cold start hurts all scale-to-zero options.

---

## 6. Recommended Architecture

**Best fit for a low-cost, scalable MVP (~200 users/month):**

- **Architecture B (recommended):**  
  - **Frontend:** Vercel or Cloud Storage + CDN (or Fly.io if you prefer one less vendor).  
  - **Backend:** Fly.io or Cloud Run (FastAPI, CPU-only, env vars for Supabase + Redis if used).  
  - **LLM:** Hugging Face **Serverless Inference API** (Option C) or a **single small Inference Endpoint** with scale-to-zero.  
  - **Why:** No GPU to manage; backend stays small; you only add one new component (HF provider implementing LLMBase). Cost stays in the tens of dollars; you can later move to a dedicated Endpoint if you need lower latency.

**Alternative if you insist on current GGUF/local behavior:**

- **Architecture A (GCP credits):** Next.js → Vercel or Cloud Storage; FastAPI → Cloud Run; LLM → Vertex AI (or a GPU container with your GGUF). Uses \$300 credits; more ops.

**Not recommended for MVP:**

- **All-in-one HF Space** (frontend + backend + optional GPU in one Space): Cold start and single-instance limits make it poor for a “production” MVP, though fine for a shareable demo.

---

## 7. Deployment Plan (High Level)

1. **Implement Hugging Face provider (for Option B or C)**  
   - New class implementing LLMBase: `complete`, `complete_json`, `stream` (if needed).  
   - Use HF Inference API (Serverless) or Inference Endpoint URL + HF_TOKEN.  
   - Wire provider in dependencies (e.g. env `WRAITH_LLM_PROVIDER=hf` → use HF provider; else LocalLLMProvider).  
   - Ensure JSON extraction and (if needed) <think> stripping work with HF model responses (Qwen2.5 may not emit <think>; adjust parsing).

2. **Containers**  
   - **Backend:** Existing Dockerfile is fine; no GPU needed when using HF. Add env for HF endpoint URL and HF_TOKEN.  
   - **Frontend:** Existing Dockerfile.prod; build with NEXT_PUBLIC_API_URL and Supabase/analytics env.

3. **Environment variables**  
   - Backend: `HF_TOKEN`, `HF_API_URL` (or use default Serverless URL), `REDIS_URL` (optional), `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `WRAITH_LLM_PROVIDER=hf`.  
   - Frontend: `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_SUPABASE_*`, `NEXT_PUBLIC_ANALYTICS_ENABLED`.

4. **Deploy backend**  
   - Fly.io: fly launch, set secrets, deploy.  
   - Or Cloud Run: build image, push to GCR/Artifact Registry, deploy with env and optional Redis (e.g. Upstash).

5. **Deploy frontend**  
   - Vercel: connect repo, set env, deploy.  
   - Or static export to Cloud Storage + CDN.

6. **LLM**  
   - If Serverless: no deploy; backend just calls API.  
   - If Inference Endpoint: create endpoint in HF, deploy model, set HF_API_URL to endpoint URL.

7. **Autoscaling and monitoring**  
   - Cloud Run / Fly.io scale by request.  
   - Add /health and /health/llm (or /health/llm that checks HF endpoint reachability).  
   - Optional: existing Prometheus/Grafana for self-hosted; or use platform metrics + Supabase analytics.

---

## 8. What Is Not Included or Easy to Miss (Project-Specific)

- **No Hugging Face client in the app:** The codebase has `LocalLLMProvider` only. `model_registry` and base.py mention HF, but there is **no class that implements LLMBase and calls Hugging Face**. You must add this (and optionally switch by env) before any HF-based deployment works.

- **Multiple LLM calls per analysis:** Each analysis does: parse, optional disambiguate, solve (hybrid LLM fallback), surface_assumptions, explain_solution, and payoff extraction (LLMPayoffExtractor) for visualizations. So 4–8+ calls per request. Remote LLM means 4–8+ network round-trips per analysis. That increases latency and (on serverless) cost. Consider batching or caching where possible (e.g. same context reused).

- **Model and format mismatch:** You currently use **Qwen3 GGUF** with **<think>...</think>** stripping and custom JSON extraction. Hugging Face offers **Qwen2.5** (and others), not Qwen3, and typically no <think> tags. So: (1) prompt/response behavior may differ; (2) _strip_think_tags can stay but may be no-op; (3) you should test parse/explain/payoff extraction with the chosen HF model before committing.

- **Supabase and analytics:** Frontend and backend depend on Supabase (analytics, env vars). Any deployment must configure NEXT_PUBLIC_SUPABASE_*, SUPABASE_URL, SUPABASE_SERVICE_KEY. HF Spaces and some PaaS have limited env slots; ensure you can set these (and that CSP / connect-src allows Supabase; you already allow api.huggingface.co).

- **Redis in production:** Prod docker-compose uses Redis for rate limit and session. If you deploy backend to Cloud Run/Fly.io, you need a Redis URL (e.g. Upstash) or accept in-memory (single instance only, no persistence across restarts).

- **Health check for “LLM”:** `/health/llm` currently checks the in-process local provider. With a remote HF provider, this should check the HF endpoint (or Serverless) reachability instead, so “LLM” health reflects the actual inference backend.

- **Streaming:** Your LLM has `stream()` and the API may use it elsewhere; the main analyze flow uses `complete`/`complete_json` only. If you later expose streaming to the client, the HF provider’s `stream()` must be implemented (e.g. calling HF streaming API if available).

- **Cost and token usage:** With 4–8+ LLM calls per analysis and 200 users, total token volume can be significant. Monitor HF usage (dashboard and/or logging) so you don’t exceed budget or hit rate limits.

- **E2E and regression:** After adding the HF provider, run your existing E2E/diagnostic (e.g. solution quality, payoff extraction) against the HF model to catch regressions (different model, different JSON style).

- **Secrets:** HF_TOKEN and Supabase keys must be in environment or a secret manager (e.g. Fly secrets, Cloud Run secrets, HF Space secrets). Never commit them; deployment docs should reference “set HF_TOKEN and Supabase vars” explicitly.

---

## Summary

- **Feasibility:** Yes. Your app can use a **Hugging Face cloud model** (Serverless or Inference Endpoint) instead of local GGUF, and the **app can be hosted** on HF (Space for demo) or, better, **backend + frontend on PaaS (Fly, Cloud Run, Vercel) with LLM on HF**.
- **Best balance for MVP:** Frontend on Vercel (or similar), backend on Fly.io or Cloud Run, LLM via **HF Serverless** or a **scale-to-zero Inference Endpoint**. Implement one **HF provider** behind LLMBase and wire it via config.
- **What’s missing in the project:** An actual HF client (LLMBase implementation), health check for remote LLM, and validation of prompts/output parsing with the chosen HF model; plus deployment and env docs that include Supabase and Redis.
