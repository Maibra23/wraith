# Documentation Review Report

**Review date:** 2026-02-24  
**Scope:** All Markdown files under docs/, specs/ (excluding local editor folders).  
**Purpose:** Identify docs that are out of date with the current codebase.

---

## Summary

| Category | Status | Action |
|----------|--------|--------|
| docs/ (core) | Minor inaccuracies | Fix timeout, model list, one pipeline description |
| docs/ (operational) | Mostly current | Update line refs where wrong |
| specs/01-backend/llm/ | **Majorly outdated** | Rewrite llm_client.md and qwen_client.md for local-only |
| specs/00-foundation/ | One spec wrong | deployment.md: scenario length 20 vs 10 |
| specs/04-integration/ | Skeleton only | deployment.md is placeholder |
| Other specs | Generally aligned | Small fixes as noted |

---

## 1. docs/API.md

**Status:** Mostly current. One factual error.

- **Outdated:** "backend inference timeout (180 s)" – Code uses `inference_timeout_seconds: int = 300` (config default 300, env `WRAITH_INFERENCE_TIMEOUT`). Should say **300 s** (or "configurable via WRAITH_INFERENCE_TIMEOUT, default 300").
- **Correct:** Endpoints (POST /analyze/, GET /analyze/{id}, POST /analyze/{id}/refine, GET /health, GET /health/llm), request/response shapes, error codes, auth, rate limits.

**Fix:** Replace "180 s" / "180 s" with "300 s" and mention WRAITH_INFERENCE_TIMEOUT where you describe timeouts.

---

## 2. docs/QUICKSTART.md

**Status:** Current.

- Prerequisites, backend/frontend setup, .env, Docker, Makefile targets, and timing notes match the repo (local GGUF, WRAITH_* config, 4B/8B models). No changes required.

---

## 3. docs/ARCHITECTURE.md

**Status:** Current.

- Diagram, components (frontend, backend, LLM, solvers, verifiers, visualization builder), data flow, and design decisions match the code. LLM section correctly describes LocalLLMProvider, config path, and prompts. No changes required.

---

## 4. docs/README.md

**Status:** One inaccuracy.

- **Outdated:** "Models: Qwen3 GGUF (8B/32B variants)" – Config and code use **4B** (primary) and **8B** (fallback). There is no 32B variant in config or .env.example.
- **Fix:** Change to "Qwen3 GGUF (4B primary, 8B fallback)" or "Qwen3 GGUF (e.g. 4B and 8B variants)".

---

## 5. docs/LOCAL_LLM_ISSUES_AND_FIXES.md

**Status:** Current.

- Describes Slowapi/Response, explanation assumptions schema, and other migration issues that match the current implementation. No changes required.

---

## 6. docs/SECURITY.md

**Status:** Current.

- Stack (llama-cpp-python, local inference, Redis/memory) and controls align with the codebase. No changes required.

---

## 7. docs/DOCKER_RUN_GUIDE.md

**Status:** Current.

- Hybrid setup (Docker for nginx/frontend/Redis/monitoring, native backend with GPU), commands, and troubleshooting match docker-compose.prod and scripts. No changes required.

---

## 8. docs/LLM_MODEL_BENCHMARK.md

**Status:** Current.

- Models (4B F16, 8B Q8), benchmark script path (`python -m backend.scripts.benchmark_llm_models`), and env vars match backend/scripts/benchmark_llm_models.py and config. No changes required.

---

## 9. docs/VISUALIZATION_COVERAGE.md

**Status:** One wrong pipeline description and line refs may be stale.

- **Outdated:** "1. **Analyzer** ([analyzer.py:105](...)) calls `build_visualizations()`" – In the code, the **Analyzer** does not call `build_visualizations`. The **route** code in `backend/src/api/routes/analyze.py` calls it inside `_format_response()` (around line 264) when building the API response. Analyzer returns an internal `AnalysisResult`; the HTTP response formatting layer builds visualizations.
- **Fix:** Say that "Response formatting in `analyze.py` (_format_response) calls `build_visualizations()` after the analyzer returns." Update the link to `analyze.py` (e.g. line 264) instead of analyzer.py:105. Optionally re-check other line numbers in that doc (e.g. visualization_builder.py) after edits.

---

## 10. docs/RESULTS_FLOW_AND_INTEGRATION.md

**Status:** Current.

- Flow, response shape (explanation with summary, action, opponent_perspective, outcome, insights, caveats, assumptions), and frontend/backend contract match responses.py and the results page. No changes required.

---

## 11. docs/PROJECT_CONTEXT.md

**Status:** Current.

- Workflow, pipeline steps, file paths, and LLM/local provider description match the codebase. No changes required.

---

## 12. docs/deployment strategy Docker.md

**Status:** Conceptual only; no code references to correct.

- Describes hybrid vs full Docker and GPU constraints. Does not need to reflect exact file paths or env var names. No changes required unless you want to add a one-line pointer to the actual compose file (e.g. docker-compose.prod.yml) and DOCKER_RUN_GUIDE.md.

---

## 13. docs/DEPLOYMENT_PHASES.md, END_TO_END_USER_JOURNEYS.md, FRONTEND_REDESIGN_CHANGELOG.md, SCENARIO_ANALYSIS_CHANGELOG.md, PIPELINE_ROBUSTNESS_REPORT.md, ROBUSTNESS_VALIDATION_REPORT.md, SUPABASE_ANALYTICS.md, SUPABASE_ANALYTICS_INTEGRATION.md, VISUALIZATION_STRATEGY_REDESIGN.md

**Status:** Not line-by-line verified; they are historical or phase docs. If you use them for current behavior, spot-check against the areas they describe (e.g. Supabase paths, pipeline steps). No critical inaccuracies found in the sampled sections.

---

## 14. specs/01-backend/llm/llm_client.md

**Status:** **Majorly outdated.**

- **Current code:** Single provider path: `get_llm_provider()` / `get_initialized_provider()` return **LocalLLMProvider** only. No `HuggingFaceClient`, no `QwenClient`, no `get_llm_client()` that chooses between HF and Ollama. No `backend/src/llm/qwen_client.py` or `backend/src/llm/hf_client.py`.
- **Doc says:** "HF_TOKEN set? → HuggingFaceClient (cloud); else → QwenClient (local Ollama)"; "get_llm_client()"; exports "QwenClient, HuggingFaceClient, get_llm_client"; "Deliverables: qwen_client.py, hf_client.py".
- **Fix:** Rewrite this spec to describe the **current** architecture:
  - Entry: `get_llm_provider()` / `get_initialized_provider()` from `backend/src/llm/__init__.py`.
  - Single implementation: **LocalLLMProvider** (backend/src/llm/local_provider.py), using llama-cpp-python and GGUF models.
  - Config: **LocalLLMConfig** (backend/src/llm/config.py), env vars `WRAITH_*` (WRAITH_MODEL_DIR, WRAITH_PRIMARY_MODEL, WRAITH_FALLBACK_MODEL, etc.).
  - Optional: Add a short "Future: HuggingFace provider" section if you plan to add HF Inference API later; do not document HF/Ollama as current.

---

## 15. specs/01-backend/llm/qwen_client.md

**Status:** **Obsolete.**

- **Current code:** No Ollama client. No `QwenClient`. No `POST /api/generate` or Ollama API. Backend uses **LocalLLMProvider** and **llama-cpp-python** with GGUF files.
- **Doc:** Entirely about Ollama (QwenClient, base_url localhost:11434, /api/generate, qwen3:4b, OLLAMA_BASE_URL, etc.).
- **Fix:** Either (a) **Remove** this file and add a one-line note in llm_client.md that "Legacy Ollama spec removed; see llm_client.md for current local provider," or (b) **Replace** it with a short "Local LLM Provider (llama-cpp-python)" spec that describes LocalLLMProvider, LocalLLMConfig, WRAITH_* env vars, and that there is no Ollama dependency.

---

## 16. specs/00-foundation/deployment.md (04-integration)

**Status:** **Partially outdated and minimal.**

- **Scenario length:** Doc says "MIN_SCENARIO_LENGTH = 20". Code has `min_length=10` in AnalyzeRequest (backend/src/models/requests.py). Should be **10**.
- **Docker / structure:** The docker-compose and Dockerfile snippets show generic structure; actual project uses `backend/` context and `backend.src.api.main:app`. Either update the snippets to match the repo (docker-compose.yml, backend/Dockerfile) or add a note that the canonical compose and Dockerfiles are in the repo root and backend/.
- **Content:** The file is very short (e.g. "Deployment Specification" plus a line or two). Consider expanding it or merging into docs/DEPLOYMENT_PHASES.md or docs/DOCKER_RUN_GUIDE.md and keeping this as a pointer.

---

## 17. specs/00-foundation/api_contracts.md

**Status:** One schema mismatch.

- **Explanation shape:** Doc says explanation has `"reasoning"` and `"tradeoffs"`. Actual API and backend model (Explanation in responses.py) use: **summary**, **action**, **opponent_perspective**, **outcome**, **insights**, **caveats**, **assumptions** (no "reasoning" or "tradeoffs").
- **Fix:** Replace the explanation section in the success response example with: summary, action, opponent_perspective, outcome, insights, caveats, assumptions (array of strings). Align with docs/API.md and backend/src/models/responses.py.

---

## 18. specs/00-foundation/project_structure.md

**Status:** Largely current.

- Backend and frontend paths (backend/src/api/, backend/src/llm/local_provider.py, config, routes, visualization_builder, etc.) match. Frontend shows both `frontend/src/app/` and `frontend/app/` in glob results; the spec shows `frontend/src/app/` and results/[sessionId] under src/app, which matches the main app router. No change strictly required; you could add a note that the app router may also live under `frontend/app/` for some Next.js setups if both exist.

---

## 19. specs/01-backend/engine/analyzer.md, prompts.md, solvers.md, verification/*.md, specs/02-frontend/*.md, specs/03-game-theory/*.md

**Status:** Spot-checked; they describe behavior and interfaces that match the current design (Analyzer pipeline, AnalysisResult, solvers, verification, frontend pages, game types). No critical mismatches. Line numbers or file paths may drift over time; update those when you touch the doc.

---

## 20. backend/src/llm/base.py and backend/src/models/llm.py (code comments)

**Status:** Minor doc/comment drift.

- **base.py:** Comment says "For cloud models use HuggingFaceClient, which uses HF_MODEL_ID / HF_TOKEN" – there is no HuggingFaceClient in the repo. Either remove that sentence or change to "For future cloud models, a separate provider could use HF_MODEL_ID / HF_TOKEN."
- **models/llm.py:** Comment "Returned by QwenClient.call()" – there is no QwenClient. Change to "Returned by LLM provider complete() / complete_json()" or similar.

---

## Recommended action list

1. **API.md:** Change backend inference timeout from 180 s to 300 s; mention WRAITH_INFERENCE_TIMEOUT.
2. **README.md:** Change "8B/32B variants" to "4B primary, 8B fallback" (or equivalent).
3. **VISUALIZATION_COVERAGE.md:** Correct pipeline: build_visualizations is called from analyze.py _format_response, not from Analyzer; fix link/line to analyze.py.
4. **specs/01-backend/llm/llm_client.md:** Rewrite for current architecture (get_llm_provider, LocalLLMProvider only, LocalLLMConfig, WRAITH_*). Remove or reframe HF/Ollama as future/legacy.
5. **specs/01-backend/llm/qwen_client.md:** Remove or replace with a short "Local LLM Provider" spec; no Ollama.
6. **specs/00-foundation/deployment.md (04-integration):** Fix MIN_SCENARIO_LENGTH to 10; align Docker snippets with repo or add pointer to real compose/Dockerfiles.
7. **specs/00-foundation/api_contracts.md:** Update explanation response schema to summary, action, opponent_perspective, outcome, insights, caveats, assumptions.
8. **Code comments:** base.py and models/llm.py – adjust comments so they do not refer to QwenClient or HuggingFaceClient as current.

---

**End of report.**
