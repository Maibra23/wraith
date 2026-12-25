# Architecture

## System diagram

```
                    ┌─────────────────────────────────────────────────────────┐
                    │                      Frontend (Next.js)                  │
                    │  Input → Analyze → Results (recommendation, viz, export) │
                    └─────────────────────────────┬───────────────────────────┘
                                                  │ HTTP (REST)
                    ┌─────────────────────────────▼───────────────────────────┐
                    │                    Backend (FastAPI)                   │
                    │  /analyze, /analyze/{id}, /analyze/{id}/refine, /health │
                    │  Caching, rate limiting, validation, error handling     │
                    └─────────────────────────────┬───────────────────────────┘
                    ┌─────────────────────────────┼───────────────────────────┐
                    │                             │                           │
                    ▼                             ▼                           ▼
            ┌───────────────┐           ┌─────────────────┐         ┌──────────────────┐
            │  LLM layer    │           │  Core analyzer   │         │  In-mem (Redis   │
            │  (HF router)  │           │  Parse → Classify│         │   optional)      │
            │  Parse, explain│           │  → Solve → Verify│         │  Rate limit   │
            └───────────────┘           └────────┬────────┘         │  Session      │
                                                │                   └──────────────┘
                                                ▼
            ┌───────────────────────────────────────────────────────────────────┐
            │                         Solvers (deterministic)                     │
            │  Matrix, ZeroSum, Bargaining, Extensive, Cooperative, Auction, …   │
            └───────────────────────────────────────────────────────────────────┘
                                                │
                                                ▼
            ┌───────────────────────────────────────────────────────────────────┐
            │                      Visualization Builder                          │
            │  Matrix, Bar, Tree, Pareto, Timeline, Simplex, Shapley (7 types)    │
            └───────────────────────────────────────────────────────────────────┘
```



## Current Architecture Overview

The Wraith pipeline follows: **Parse -> Classify -> Solve -> Verify -> Explain -> Visualize**

```mermaid
flowchart TD
    subgraph LLM_Based["LLM-Based Components"]
        Parse["1. Parse Scenario"]
        Disambiguate["3b. LLM Disambiguation"]
        Explain["5. Explain Solution"]
        Assumptions["6. Surface Assumptions"]
    end

    subgraph Deterministic["Deterministic Components"]
        Classify["3a. Rule-Based Classification"]
        Solve["4. Mathematical Solvers"]
        Verify["5. Equilibrium Verifiers"]
        Visualize["7. Visualization Builder"]
    end

    Input["User Scenario"] --> Parse
    Parse --> Classify
    Classify -->|"confidence < 0.6"| Disambiguate
    Classify -->|"confidence >= 0.6"| Solve
    Disambiguate --> Solve
    Solve --> Verify
    Verify --> Explain
    Explain --> Assumptions
    Assumptions --> Visualize
    Visualize --> Output["API Response"]
```



## Component overview

### Frontend

- **Next.js** app (App Router) with React and TypeScript.
- **Pages**: home (scenario input), results (recommendation, visualizations, refinement), export (PDF).
- **API client**: calls backend `/analyze`, `/analyze/{id}`, `/analyze/{id}/refine`; handles errors and retries.
- **State**: analysis result and session ID; optional React Query for caching.
- **Build**: standalone output for Docker; lazy-loaded charts (e.g. Recharts) for smaller initial bundle.

### Backend

- **FastAPI** app: routing, validation (Pydantic), middleware (CORS, gzip, rate limit, auth, security headers, request ID).
- **Routes**: `POST /analyze`, `GET /analyze/{session_id}`, `POST /analyze/{session_id}/refine`, `GET /health`, `GET /health/llm`.
- **Session store**: in-memory (default); optional Redis via RATE_LIMIT_STORAGE. Docker compose uses in-memory only.
- **Cache**: in-memory cache for GET analysis responses (e.g. 1h TTL); invalidated on refine.
- **Orchestration**: core analyzer runs parse → classify → solve → verify → explain and uses session store and cache. PipelineContext carries upstream results (classification reasoning, solver name, verification status) through stages for richer explanations.

### LLM layer

- **Role**: Parse scenario text into structured game context; optional classification disambiguation when confidence < 0.6; generate explanations and surface assumptions. Does **not** compute equilibria or verify solutions.
- **Implementation**: Hosted Qwen models, called over HTTPS through the Hugging Face router and served by DeepInfra. Provider: `backend/src/llm/hf_serverless_provider.py`; the live model chain is set in `backend/fly.toml`. The scenario text is part of these calls, so it leaves the server.
- **Optional local models**: on your own machine you can set `WRAITH_LLM_PROVIDER=local` and use GGUF files with `llama-cpp-python` (`backend/src/llm/local_provider.py`). This is off by default and not installed on the live server.
- **Prompts**: parse, classify, explain; JSON schemas for structured extraction. See `backend/src/llm/prompts/`.
- **Limits**: one time limit per AI call across the whole model chain, and a daily ceiling on AI requests for all visitors together (`backend/src/llm/budget.py`).

### Solvers

- **Role**: compute equilibria and solutions from a structured game context (deterministic, no LLM).
- **Types**: matrix games (e.g. prisoner’s dilemma), zero-sum, bargaining (Nash, Rubinstein), extensive form, cooperative, auctions, etc.
- **Routing**: game type from classification → solver selected by router; solution and optional equilibrium passed to verifiers and then to response formatting.

### Verifiers

- **Role**: check that solver output is mathematically consistent (e.g. Nash conditions, bargaining feasibility). No LLM.
- **Output**: verification result attached to analysis metadata (`verification_passed`).

### Visualization Builder

- **Role**: Generate appropriate visualizations based on game type, context, and solution. Produces data payloads consumed by frontend components.
- **Implementation**: `backend/src/api/visualization_builder.py` – routes by game type category and constructs visualization data.
- **Coverage**: All 35 game types supported with 1-3 complementary visualizations each.
- **Types**: 7 visualization types:
  1. **Matrix** – Payoff grids for simultaneous games (2×2 to N-player with slicing)
  2. **Bar Chart** – Equilibrium payoff comparisons
  3. **Game Tree** – Sequential decision trees with equilibrium path highlighting
  4. **Pareto Frontier** – Bargaining space with feasible region and solution points
  5. **Timeline** – Round-by-round evolution for repeated games
  6. **Strategy Simplex** – Mixed strategy probability distributions
  7. **Shapley Breakdown** – Value allocation for cooperative/coalition games
- **Routing Logic**:
  - Classic 2×2 games → Matrix + Bar + Simplex (if mixed)
  - Bargaining games → Pareto + Bar (+ Tree if sequential)
  - Sequential games → Tree + Matrix (normal form) + Bar
  - Repeated games → Timeline + Matrix (stage game) + Bar
  - Multi-player games → Matrix (sliced) + Bar + Simplex
  - Signaling games → Tree + Bar
  - Auction games → Bar + Simplex
  - Cooperative games → Shapley + Bar
- **Fallback**: Always returns at least one visualization; defaults to bar chart if no specific handler.
- **Documentation**: `backend/src/api/visualization_builder.py`; `backend/tests/unit/test_visualizations.py` pins what each game family shows.

## Data flow

1. **Submit** – User enters scenario → frontend `POST /analyze` with `{ scenario, language?, example? }`.
2. **Parse** – Backend sends the text to the language model to extract players, actions, payoffs, timing, information, etc. into a `GameContext`.
3. **Classify** – Rule-based (and optional LLM) classification → game type and confidence.
4. **Solve** – Router picks solver; solver runs on context → solution (and optional equilibrium).
5. **Verify** – Verifier checks solution; result stored in analysis metadata.
6. **Explain** – LLM generates reasoning/assumptions from context and solution (parallel execution).
7. **Visualize** – Visualization builder constructs appropriate viz data based on game type.
8. **Store & respond** – Result saved in session store; response (and optional cache entry) returned with `analysis_id`, visualizations array.
9. **Retrieve** – Frontend or client calls `GET /analyze/{id}`; backend returns from cache or session store.
10. **Refine** – User changes parameters → `POST /analyze/{id}/refine` with `param_adjustments`; backend re-runs from solve step, updates store, invalidates cache, returns new result.

## Key design decisions

- **LLM for language, code for math** – Parsing and explanation use the LLM; classification can use rules + LLM; solving and verification are deterministic code only.
- **Session-based retrieval** – Analysis is keyed by `analysis_id` (session ID); no long-term user accounts in the base design.
- **Caching** – GET analysis responses cached (e.g. 1h) to reduce load; refine invalidates cache for that session.
- **Rate limiting** – Applied per endpoint (e.g. stricter on `/analyze` and `/refine`); storage in memory or Redis.
- **Optional auth** – API keys supported via `API_KEYS`; every route except `/analyze` and `/health` needs an `X-API-Key` header. Without keys, a development server is open and production keeps those routes closed.
- **Health** – `/health/live` never calls the model (Fly uses it). `/health` and `/health/llm` report whether the model answered its latest call.
- **Hosted language model** – The scenario text is sent to an outside provider. The text box says so and asks people to leave out personal details. `docs/SECURITY.md` lists what is sent and what is kept.
- **Visualization completeness** – All 35 supported game types have tailored visualizations. System guarantees at least one meaningful visualization per analysis.
- **Documentation** – `docs/API.md`, `docs/SECURITY.md` and the deployment guide in `docs`.
