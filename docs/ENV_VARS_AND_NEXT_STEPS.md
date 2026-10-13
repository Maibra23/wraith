# Environment Variables and Next Steps

## Purpose and Effects of Environment Variables

### Local LLM (llama-cpp / GGUF)

| Variable | Default | Purpose | Effect |
|----------|---------|---------|--------|
| **WRAITH_MODEL_DIR** | Windows: `C:\wraith-llm\models`; Mac/Linux: `~/wraith-llm/models` | Directory containing GGUF model files | Where the backend looks for primary and fallback models. Override in .env if your models are elsewhere. |
| **WRAITH_PRIMARY_MODEL** | `Qwen3-4B-Instruct-2507-F16.gguf` | Filename of the first model to load | If this file is missing, the fallback model is used. |
| **WRAITH_FALLBACK_MODEL** | `Qwen3-8B-Q8_0.gguf` | Filename of the backup model | Used when the primary model fails to load or is not found. |
| **WRAITH_CTX_SIZE** | `8192` | Context window size (tokens) | Larger values allow longer scenarios and prompts but use more VRAM/RAM. Reduce (e.g. 4096) if you run out of memory. |
| **WRAITH_GPU_LAYERS** | `-1` | Number of layers to run on GPU | `-1` = all on GPU; `0` = CPU only. Use `0` if you have no GPU or want to avoid VRAM. Use a positive number (e.g. 20) to offload only part of the model. |
| **WRAITH_MAX_GPU_USAGE** | `0.90` | Max fraction of GPU VRAM to use (0.0–1.0) | When current usage is at or above this, the backend uses partial GPU offload (see WRAITH_GPU_LAYERS_OVER_CAP) instead of full GPU to stay under the cap. |
| **WRAITH_GPU_LAYERS_OVER_CAP** | `24` | Number of GPU layers when VRAM is at/over cap | When VRAM usage >= WRAITH_MAX_GPU_USAGE, this many layers are offloaded to GPU (partial offload) so inference still uses GPU while respecting the cap. Set to 0 to force CPU when over cap. |
| **WRAITH_TEMPERATURE** | `0.7` | Sampling temperature for completions | Lower (e.g. 0.3) = more deterministic, better for JSON/solvers. Higher = more varied text. |
| **WRAITH_MAX_TOKENS** | `2048` | Max tokens per completion | Limits response length. Increase if long explanations or large JSON outputs are truncated. |
| **WRAITH_INFERENCE_TIMEOUT** | `300` | Max seconds per LLM call | If a request takes longer, it fails. Increase on slow hardware; decrease to fail faster. |

### HuggingFace (cloud / serverless)

| Variable | Purpose | Effect |
|----------|---------|--------|
| **HF_TOKEN** | Your HuggingFace API token | Required when using HuggingFace as the LLM backend. Used for auth. |
| **HF_MODEL_ID** | Primary HuggingFace model id with provider (e.g. `Qwen/Qwen3-235B-A22B-Instruct-2507:scaleway`) | Overrides local model when the app is configured to use HuggingFace. |
| **HF_MODEL_FALLBACKS** | Comma-separated list of fallback model ids with provider (e.g. `Qwen/Qwen3-Next-80B-A3B-Instruct:deepinfra`) | Used when the primary HF model is unavailable. |

---

## What to Do Next

1. **Verify local setup** – Run the local LLM integration test (model load, completion, JSON, solvers, payoff extractor).
2. **Run unit tests** – After the integration test passes, run the full backend test suite (mocked LLM).
3. **Start the backend** – Start the server so you can hit the API.
4. **Test the API** – Send a real scenario (e.g. bargaining) to `/analyze` and check the response.
5. **Optional: HuggingFace** – When you want to use a cloud model, set `HF_TOKEN` and `HF_MODEL_ID` (and optionally `HF_MODEL_FALLBACKS`) as needed by your deployment.

---

## Commands to Run Manually

Use these in order. All paths assume project root is `C:\Users\Mustafa Ibrahim\wraith` unless stated otherwise.

### 1. Test local LLM integration (run first)

```powershell
cd "C:\Users\Mustafa Ibrahim\wraith"
python scripts/test_local_llm_integration.py
```

This checks: model loading (GPU/CPU), basic completion, JSON completion (for solvers), Nash Bargaining solver, Stackelberg solver, Coalition/Shapley solver, and payoff extractor for visualization.

### 2. Run unit tests (after local LLM test passes)

```powershell
cd "C:\Users\Mustafa Ibrahim\wraith"
python -m pytest backend/tests/ -v
```

Run specific test files:

```powershell
python -m pytest backend/tests/test_llm_solver.py -v
python -m pytest backend/tests/test_payoff_extractor.py -v
python -m pytest backend/tests/test_visualization_llm.py -v
```

### 3. Start the backend server

```powershell
cd "C:\Users\Mustafa Ibrahim\wraith\backend"
uvicorn src.api.main:app --reload --port 8000
```

Leave this terminal open. The API will be at `http://localhost:8000`.

### 4. Test the API (in a second terminal)

**PowerShell (Windows):**

```powershell
Invoke-RestMethod -Uri "http://localhost:8000/analyze" -Method POST -ContentType "application/json" -Body '{"scenario": "Employee negotiating salary. Current job pays $50,000. New offer up to $100,000."}'
```

**Or with curl (if installed):**

```powershell
curl -X POST http://localhost:8000/analyze -H "Content-Type: application/json" -d "{\"scenario\": \"Employee negotiating salary. Current job pays $50,000. New offer up to $100,000.\"}"
```

### 5. Optional: set environment variables before running

To tune the local LLM before starting the server or running tests:

```powershell
$env:WRAITH_MODEL_DIR = "C:\wraith-llm\models"
$env:WRAITH_GPU_LAYERS = "-1"
$env:WRAITH_CTX_SIZE = "8192"
$env:WRAITH_MAX_TOKENS = "2048"
$env:WRAITH_TEMPERATURE = "0.3"
```

For HuggingFace later:

```powershell
$env:HF_TOKEN = "your_token_here"
$env:HF_MODEL_ID = "Qwen/Qwen3-235B-A22B-Instruct-2507:scaleway"
```

---

## Test summary (reference)

| Test file                 | Purpose                              |
|---------------------------|--------------------------------------|
| test_llm_solver.py        | LLM solver + hybrid factory          |
| test_payoff_extractor.py  | Payoff extraction for game types     |
| test_visualization_llm.py | Visualization rendering with LLM     |
| unit/*.py                 | Core solvers and utilities            |

Run the local integration test first so the Qwen3 model is verified with the solver and visualization pipeline before relying on the API.
