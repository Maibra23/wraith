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
            ┌───────────────┐           ┌─────────────────┐         ┌──────────────┐
            │  LLM layer    │           │  Core analyzer   │         │  Redis        │
            │  (HF / Ollama)│           │  Parse → Classify│         │  (optional)   │
            │  Parse, explain│           │  → Solve → Verify│         │  Rate limit   │
            └───────────────┘           └────────┬────────┘         │  Session      │
                                                │                   └──────────────┘
                                                ▼
            ┌───────────────────────────────────────────────────────────────────┐
            │                         Solvers (deterministic)                     │
            │  Matrix, ZeroSum, Bargaining, Extensive, Cooperative, Auction, …   │
            └───────────────────────────────────────────────────────────────────┘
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
- **Session store**: in-memory or Redis; stores analysis result by session ID; used for GET and refine.
- **Cache**: in-memory cache for GET analysis responses (e.g. 1h TTL); invalidated on refine.
- **Orchestration**: core analyzer runs parse → classify → solve → verify → explain and uses session store and cache.

### LLM layer

- **Role**: parse scenario text into structured game context; optional classification disambiguation; generate explanations. Does **not** compute equilibria or verify solutions.
- **Implementation**: Hugging Face Inference API (primary) or Ollama; client behind an abstract interface used by the analyzer.
- **Prompts**: parse, classify, explain (and optionally assumptions); schemas for JSON extraction.

### Solvers

- **Role**: compute equilibria and solutions from a structured game context (deterministic, no LLM).
- **Types**: matrix games (e.g. prisoner’s dilemma), zero-sum, bargaining (Nash, Rubinstein), extensive form, cooperative, auctions, etc.
- **Routing**: game type from classification → solver selected by router; solution and optional equilibrium passed to verifiers and then to response formatting.

### Verifiers

- **Role**: check that solver output is mathematically consistent (e.g. Nash conditions, bargaining feasibility). No LLM.
- **Output**: verification result attached to analysis metadata (`verification_passed`).

## Data flow

1. **Submit** – User enters scenario → frontend `POST /analyze` with `{ scenario, language?, privacy_mode? }`.
2. **Parse** – Backend calls LLM to extract players, actions, payoffs, timing, information, etc. into a `GameContext`.
3. **Classify** – Rule-based (and optional LLM) classification → game type and confidence.
4. **Solve** – Router picks solver; solver runs on context → solution (and optional equilibrium).
5. **Verify** – Verifier checks solution; result stored in analysis metadata.
6. **Explain** – LLM generates reasoning/assumptions from context and solution.
7. **Store & respond** – Result saved in session store; response (and optional cache entry) returned with `analysis_id`.
8. **Retrieve** – Frontend or client calls `GET /analyze/{id}`; backend returns from cache or session store.
9. **Refine** – User changes parameters → `POST /analyze/{id}/refine` with `param_adjustments`; backend re-runs from solve step, updates store, invalidates cache, returns new result.

## Key design decisions

- **LLM for language, code for math** – Parsing and explanation use the LLM; classification can use rules + LLM; solving and verification are deterministic code only.
- **Session-based retrieval** – Analysis is keyed by `analysis_id` (session ID); no long-term user accounts in the base design.
- **Caching** – GET analysis responses cached (e.g. 1h) to reduce load; refine invalidates cache for that session.
- **Rate limiting** – Applied per endpoint (e.g. stricter on `/analyze` and `/refine`); storage in memory or Redis.
- **Optional auth** – API keys supported via `API_KEYS`; when unset, endpoints are public for development.
- **Health** – `/health` is cheap (no LLM); `/health/llm` checks LLM connectivity for operational visibility.
