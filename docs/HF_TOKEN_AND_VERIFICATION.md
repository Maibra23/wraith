# HuggingFace token and verification guide

## Where to add the access token

The backend reads the Hugging Face token from a **.env file in the repository root** (the folder that contains `backend/`, `frontend/`, `scripts/`, etc.).

- **Path:** `<repo_root>/.env`
- **Variable name:** `HF_TOKEN` (or `HUGGINGFACE_TOKEN`)
- **Example line in .env:** `HF_TOKEN=hf_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx`

The `.env` file is in `.gitignore`, so it is **not** in the GitHub repo. On a new machine (e.g. after cloning), you must create it yourself.

### Creating .env on a new machine (Mac or Windows)

1. Open a terminal in the repo root (where you see `backend`, `frontend`, `scripts`).
2. Copy the example file:
   - **Mac/Linux:** `cp .env.example .env`
   - **Windows (cmd):** `copy .env.example .env`
   - **Windows (PowerShell):** `Copy-Item .env.example .env`
3. Edit `.env` and set your token:
   - **Mac:** `nano .env` or open in VS Code.
   - **Windows:** Notepad or VS Code: `notepad .env` or open the file in the editor.
4. Add or uncomment the line:
   ```
   HF_TOKEN=hf_YourActualTokenHere
   ```
   Get a token from: https://huggingface.co/settings/tokens (create with permission **“Make calls to the serverless Inference API”**).
5. Save the file. The backend and scripts load it from the repo root automatically.

### Changing the token after the backend is running

After changing `HF_TOKEN` (or `HUGGINGFACE_TOKEN`) in `.env`, **restart the backend** (`make dev` or `make backend-run`) so the new token is loaded. If you do not restart, the next request that gets a **401 Unauthorized** from HuggingFace will trigger an automatic reload of the token from `.env` and one retry; if the updated token is valid, that request will succeed without a manual restart.

---

## Main and fallback models (with providers)

Defaults in the app:

- **Main model:** `Qwen/Qwen3-235B-A22B-Instruct-2507:scaleway` (Qwen3-235B-Instruct-2507 on **Scaleway**)
- **Fallback models:** `Qwen/Qwen3-Next-80B-A3B-Instruct:deepinfra`, `meta-llama/Llama-3.3-70B-Instruct:together` (Qwen3-Next-80B on **DeepInfra**; Llama-3.3-70B on Together as last resort)

Set these in `.env` (include the `:provider` suffix so each model uses the right inference provider):

```
HF_MODEL_ID=Qwen/Qwen3-235B-A22B-Instruct-2507:scaleway
HF_MODEL_FALLBACKS=Qwen/Qwen3-Next-80B-A3B-Instruct:deepinfra
```

If you omit the `:provider` part, you can set `HF_MODEL_SUFFIX` and the app will append it to every model in the chain (same provider for all). With the defaults above, the full model ids are already set, so `HF_MODEL_SUFFIX` can be left unset.

---

## How we connect to HuggingFace (direct to models)

The app talks to HuggingFace’s **OpenAI-compatible** inference API:

- **Endpoint:** `https://router.huggingface.co/v1/chat/completions`
- **Auth:** `Authorization: Bearer <HF_TOKEN>`
- **Model ID:** e.g. `Qwen/Qwen3-235B-A22B-Instruct-2507:scaleway` (repo + `:provider`)

So it is a **direct** call to the HF inference stack; the router routes to the right backend (e.g. DeepInfra) based on the model id (including the `:deepinfra` suffix). We use `httpx` to POST to the same OpenAI-compatible endpoint that `InferenceClient.chat.completions.create()` uses; the request/response format is the same. So the behaviour is equivalent to:

```python
from huggingface_hub import InferenceClient
client = InferenceClient(api_key=os.environ["HF_TOKEN"])
completion = client.chat.completions.create(
    model="Qwen/Qwen3-235B-A22B-Instruct-2507:scaleway",
    messages=[{"role": "user", "content": "..."}],
    ...
)
```

We use async HTTP (httpx) instead of the InferenceClient so the rest of the app stays async. The request body and URL are the same as curl and the OpenAI client; model IDs with `:deepinfra`, `:scaleway`, etc. work the same way.

**Test with curl (after setting HF_TOKEN in shell):**
```bash
curl https://router.huggingface.co/v1/chat/completions \
  -H "Authorization: Bearer $HF_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"model":"Qwen/Qwen3-235B-A22B-Instruct-2507:scaleway","messages":[{"role":"user","content":"What is the capital of France?"}],"stream":false,"max_tokens":50}'
```

**Compatibility:** The Wraith backend (`backend/src/llm/hf_serverless_provider.py`) sends the same request: `POST https://router.huggingface.co/v1/chat/completions` with `Authorization: Bearer <HF_TOKEN>` and JSON body `{ "model": "<model_id>", "messages": [...], "stream": false, ... }`. So if any verify script or curl works, the backend will use the same format successfully.

---

## How to verify the token and setup

### 1. Token and Inference API (no server needed)

From the **repo root** you can use either one script or both:

**Option A – Curl-style (stdlib only, same as our backend):**
```bash
python3 scripts/verify_hf_curl.py
```
Uses a direct POST to `https://router.huggingface.co/v1/chat/completions` with your token and model. No extra packages. This is the same format the Wraith backend uses (httpx to the same URL and body).

**Option B – OpenAI-compatible client:**
```bash
pip install openai
python3 scripts/verify_hf_openai.py
```
Uses `openai.OpenAI(base_url="https://router.huggingface.co/v1", api_key=HF_TOKEN)`. Same API contract.

**Option C – Main script (tries both):**
```bash
python3 scripts/verify_hf_token.py
```
Loads `.env`, optionally runs whoami (may 401 for inference-only tokens), then tries curl-style and then OpenAI client if installed. If either succeeds, the token works with the inference API in the same way as the backend.

If you see “Result: Token works with inference API” (or “OK” from the curl or OpenAI script), the token and permissions are correct.

If the script says “.env file: ... NOT FOUND”, create `.env` in the repo root (e.g. from `.env.example`) and add `HF_TOKEN=...`.

### 2. Backend health (provider = HF)

Start the API (from repo root, with `.env` and `HF_TOKEN` set):

```bash
# Optional: force HF provider
export WRAITH_LLM_PROVIDER=hf

# Start backend (example)
cd backend && python3 -m uvicorn backend.src.api.main:app --host 0.0.0.0 --port 8000
# or from repo root:
python3 -m uvicorn backend.src.api.main:app --host 0.0.0.0 --port 8000
```

Then:

- **Overall health:**  
  `curl http://localhost:8000/health`  
  You should see `"status": "healthy"` and under `llm` something like `"active_model": "Qwen/Qwen3-235B-A22B-Instruct-2507:scaleway"`.

- **LLM status only:**  
  `curl http://localhost:8000/health/llm`  
  Should show `loaded: true` and the same `active_model`.

If `HF_TOKEN` is set and you didn’t set `WRAITH_LLM_PROVIDER=local`, the app uses HuggingFace by default, so this confirms the HF provider is active.

### 3. One full analysis (recommended)

Send a real scenario to the analyze endpoint (e.g. from the frontend or with curl). In the response, check `metadata.model_used`: it should be the HF model id (e.g. `Qwen/Qwen3-235B-A22B-Instruct-2507:scaleway`). That confirms end-to-end use of the HF model.

---

## LLM calls per user (one Analyze)

From the current pipeline and end-to-end journey:

| Step                    | LLM calls | When |
|-------------------------|-----------|------|
| Parse scenario          | 1         | Always |
| Disambiguate class.     | 0 or 1    | Only if classification confidence &lt; 0.6 |
| Solver (LLM fallback)   | 0 or 1+   | Only if deterministic solver fails / not implemented for that type |
| Surface assumptions     | 1         | Always |
| Explain solution        | 1         | Always |
| Visualization payoffs   | 0 or 1–4  | Only for some game types (e.g. Stackelberg, coalition) when LLM payoff extraction is used |

So for **one** “Analyze” (one scenario, one click):

- **Typical:** about **3–6** LLM calls (parse + assumptions + explain, plus optional disambiguate and/or solver/visualization).
- **Upper bound:** up to about **9** calls in cases with disambiguation, LLM solver fallback, and several LLM-based visualizations.

Refine (What-If) reuses the same session and re-runs from the solving step, so it adds another **2** LLM calls (assumptions + explain) per refine, and no new parse.

---

## All approaches to verify HF token is working

Use any of these from the **repo root** (with `HF_TOKEN` set in `.env`).

| # | Method | Command | Notes |
|---|--------|---------|--------|
| 1 | **Curl-style script** | `python3 scripts/verify_hf_curl.py` | No extra deps. Same request as backend. Uses `HF_MODEL_ID` from `.env` (default `Qwen/Qwen3-235B-A22B-Instruct-2507:scaleway`). |
| 2 | **OpenAI client script** | `pip install openai` then `python3.11 scripts/verify_hf_openai.py` (or `python3` if it has openai) | Same API as backend. Use the Python that has `openai` installed. |
| 3 | **Main verify script** | `python3 scripts/verify_hf_token.py` | Tries whoami (optional), then curl-style, then OpenAI client. Success if either [1] or [2] works. |
| 4 | **curl (shell)** | Export `HF_TOKEN` from `.env`, then run the curl command from the "Test with curl" section above. | One-line test. Expect JSON with `choices[0].message.content` on success; `{"error":"..."}` on failure. |
| 5 | **Backend health** | Start API, then `curl http://localhost:8000/health` and `curl http://localhost:8000/health/llm` | Confirms HF provider is loaded and `active_model` is your HF model id. |
| 6 | **Full analysis** | Run one analyze (frontend or API). Check response `metadata.model_used`. | Confirms end-to-end: token, model, and provider work for real requests. |

**Success:** Scripts print "OK" or "Token works with inference API". Curl returns JSON with a `choices` array. Health shows `llm.loaded: true` and `active_model` like `Qwen/Qwen3-235B-A22B-Instruct-2507:scaleway`.

**Failure:** Scripts print "FAIL" and often an error message (e.g. `model_not_supported` = wrong provider for that model; `Invalid username or password` = token not set or wrong in that shell).

---

## Cloud request count and where requests come from

The HF serverless provider counts every HTTP request sent to the HuggingFace router (chat completions and streaming). You can see the total since the process started via:

- **GET /health/llm** — response includes `cloud_request_count` (number of requests to the cloud LLM since backend start).

### What generates cloud requests

| Source | Requests per action | Notes |
|--------|---------------------|--------|
| **GET /health** | Previously 1 per call; now 0 after first success | Each call used to run a real "Say ok" completion. Now the backend only calls the cloud on the first successful health check; later /health responses use cached status so they do not add to the count. |
| **POST /analyze/** (one scenario) | About 4–12+ | One parse (1–4 attempts), optional disambiguate (1), solver steps (1–4), surface_assumptions (1), explain_solution (1). Retries and fallbacks add more. |
| **POST /analyze/{id}/refine** | About 2–6+ | Re-solve and re-explain; no parse. |
| **POST /llm/chat** | 1 per call | Single completion. |

If you see a large count (e.g. 59) with little or no use of the analyze UI, the usual cause was **repeated GET /health** (e.g. a dashboard, load balancer, or script polling /health). With the health-check change above, only the first /health after startup triggers one cloud request; further /health calls do not.
