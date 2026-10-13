# Running Wraith on macOS

The repo was originally set up on Windows. On a MacBook we assume **HuggingFace inference only** — no local LLM or GGUF models. The Makefile and scripts detect the OS and do not require or check for any local model path on Mac.

## MacBook = HF-only (no local LLM)

Your MacBook does not need (and we do not use) any local LLM:

- All inference goes to HuggingFace (Scaleway/DeepInfra/Together) via `HF_TOKEN` and `HF_MODEL_ID` / `HF_MODEL_FALLBACKS`.
- No `WRAITH_MODEL_DIR`, no GGUF files, and no llama-cpp on the machine.
- `scripts/start-backend.sh` and `make backend-run` / `make backend-run-prod` on Mac never touch or validate a model directory; they just load .env and start the API.

So the Mac setup is HF-only by design. If you ever add a local LLM on Mac, you’d set `WRAITH_LLM_PROVIDER=local` and `WRAITH_MODEL_DIR` (e.g. `~/wraith-llm/models`); until then, no adjustment is needed.

## Is it safe to run the app and call /health on Mac?

Yes. With HuggingFace (HF_TOKEN set in .env):

- No local model path or GGUF files are required.
- Start the backend with `make backend-run` (or `make backend-run-prod` if you use .env.production).
- Call `make api-health` or `curl http://localhost:8000/health` — both work the same on Mac and Windows.

No code or path changes are required for health checks.

## How we call HuggingFace (curl-style vs other methods)

- The backend uses a single approach: **HTTP POST with httpx** to `https://router.huggingface.co/v1/chat/completions` (same as “curl-style”).
- The verification scripts (`verify_hf_curl.py`, `verify_hf_openai.py`, `verify_hf_token.py`) are for **testing your token and model**; they are not used by the app at runtime.
- So: **the “optimal” approach for the app is the one already in the backend (httpx to the router).** Curl-style and the backend are the same; the OpenAI-compatible script is only to confirm compatibility. HuggingFace MCP in the IDE is separate (Hub/datasets, etc.) and does not replace the backend’s inference calls.

## Python 3.11 is the standard (no pyenv)

**This project uses Python 3.11 as the standard. You do not need pyenv.**

- Make and scripts prefer `python3.11`, then `python3`, then `python`. Run `make python-check` to verify; it will warn if you’re not on 3.11.
- On macOS, install 3.11 if needed: `brew install python@3.11`. Then ensure `python3.11` is on your PATH (e.g. `/usr/local/bin/python3.11` or `/opt/homebrew/bin/python3.11`), or alias `python3` to it in your shell config.
- If you see **“pyenv: command not found”**, ignore it—the repo never runs pyenv. Use `make` or `python3.11` / `python3` instead.

## Make and OS detection

The Makefile detects the OS (macOS, Linux, or Windows) and adjusts:

- **backend-run:** Uses `python3.11` (preferred), then `python3`, then `python`; works on Mac and Windows (e.g. Git Bash).
- **backend-run-prod:** On **Windows** it runs `scripts/start-backend.ps1` (PowerShell). On **macOS/Linux** it runs `scripts/start-backend.sh` (loads .env.production if present, then uvicorn). No need to remember which script to run.
- **stop:** Uses `scripts/kill_dev_ports.py`; works on Mac and Windows.
- **setup-env, api-health, llm-check, frontend-*, docker-*:** Unchanged; work on both.

So you can use the same `make` commands on your MacBook (e.g. `make api-health`, `make backend-run`, `make backend-run-prod`) without editing the Makefile.
