# Project structure

wraith/
├── specs/                          # Specifications (source of truth)
│   ├── 00-foundation/
│   │   ├── project_structure.md
│   │   ├── api_contracts.md
│   │   └── data_models.md
│   ├── 01-backend/
│   │   ├── llm/
│   │   │   ├── llm_client.md
│   │   │   ├── prompts.md
│   │   │   └── qwen_client.md
│   │   ├── solvers/
│   │   │   ├── solvers.md
│   │   │   └── advanced _solvers.md
│   │   ├── verification/
│   │   │   ├── nash_verifier.md
│   │   │   ├── bargaining_verifier.md
│   │   │   └── fallback_solvers.md
│   │   └── engine/
│   │       └── analyzer.md
│   ├── 02-frontend/
│   │   ├── design_system.md
│   │   ├── page1_input.md
│   │   ├── page2_results.md
│   │   └── page3_export.md
│   ├── 03-game-theory/
│   │   ├── game_definitions.md
│   │   ├── llm_prompts.md
│   │   └── verification_rules.md
│   └── 04-integration/
│       ├── testing_strategy.md
│       └── deployment.md
│
├── backend/
│   ├── src/
│   │   ├── api/
│   │   │   ├── main.py              # FastAPI app, CORS, middleware
│   │   │   ├── visualization_builder.py  # Builds viz payloads by game type
│   │   │   ├── dependencies.py
│   │   │   ├── routes/
│   │   │   │   ├── analyze.py       # POST /analyze/, GET /analyze/{id}, POST /analyze/{id}/refine
│   │   │   │   └── health.py       # GET /health, GET /health/llm
│   │   │   └── middleware/
│   │   ├── core/
│   │   │   ├── analyzer.py         # Main orchestration (parse → classify → solve → verify → explain)
│   │   │   └── pipeline_context.py
│   │   ├── llm/
│   │   │   ├── base.py             # LLM interface
│   │   │   ├── local_provider.py   # Local GGUF (llama-cpp-python)
│   │   │   ├── config.py           # WRAITH_* env config
│   │   │   ├── service.py          # Parse, classify disambiguate, explain
│   │   │   ├── prompts/            # parse.py, classify.py, explain.py, schemas.py
│   │   │   └── ...
│   │   ├── verifiers/
│   │   │   ├── equilibrium_verifier.py
│   │   │   ├── equilibrium.py
│   │   │   ├── bargaining_verifier.py
│   │   │   ├── format_bridge.py
│   │   │   └── status.py
│   │   ├── solvers/
│   │   │   ├── factory.py
│   │   │   ├── matrix.py, bargaining.py, extensive.py, cooperative.py, auction.py, zero_sum.py, fallback.py
│   │   │   └── ...
│   │   ├── game_theory/
│   │   │   ├── definitions.py      # GameType enum (35 types), characteristics
│   │   │   └── rules.py            # GameClassifier
│   │   ├── models/
│   │   │   ├── requests.py
│   │   │   ├── responses.py
│   │   │   ├── game.py
│   │   │   ├── verification.py
│   │   │   └── ...
│   │   └── utils/
│   │       ├── validation.py
│   │       ├── session.py          # SessionStore (in-memory, TTL)
│   │       ├── cache.py
│   │       └── ...
│   ├── tests/
│   │   ├── unit/
│   │   └── integration/
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── page.tsx            # Page 1: Input
│   │   │   ├── results/
│   │   │   │   └── [sessionId]/page.tsx   # Page 2: Results
│   │   │   └── export/
│   │   │       └── [sessionId]/page.tsx   # Page 3: Export
│   │   ├── components/
│   │   │   ├── results/           # RecommendationCard, ExplanationPanel, AssumptionSliders, etc.
│   │   │   ├── visualization/     # visualization-tabs, PayoffMatrix, GameTree, etc.
│   │   │   ├── export/
│   │   │   ├── layout/
│   │   │   └── ui/
│   │   ├── lib/
│   │   │   ├── api.ts             # analyzeScenario, getAnalysis, refineAnalysis
│   │   │   ├── constants.ts
│   │   │   └── ...
│   │   ├── types/
│   │   └── hooks/
│   ├── package.json
│   └── next.config.js
│
├── docs/                            # User-facing and operational docs
├── docker-compose.yml
├── .env.example
└── README.md