# Project structure

wraith/
├── specs/                          # Specifications (source of truth)
│   ├── 00-foundation/
│   │   ├── project_structure.md
│   │   ├── api_contracts.md
│   │   └── data_models.md
│   ├── 01-backend/
│   │   ├── llm/
│   │   │   ├── qwen_client.md
│   │   │   └── prompts.md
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
│   │   │   ├── main.py           # FastAPI app
│   │   │   └── routes/
│   │   │       ├── analyze.py
│   │   │       └── refine.py
│   │   ├── core/
│   │   │   └── analyzer.py       # Main orchestration engine
│   │   ├── llm/
│   │   │   ├── base.py           # LLM interface
│   │   │   ├── qwen_client.py    # Qwen implementation
│   │   │   └── prompts.py        # Prompt templates
│   │   ├── verifiers/
│   │   │   ├── nash_verifier.py
│   │   │   └── bargaining_verifier.py
│   │   ├── solvers/
│   │   │   └── fallback.py       # Deterministic solvers
│   │   ├── game_theory/
│   │   │   ├── definitions.py    # Game type definitions
│   │   │   └── rules.py          # Classification rules
│   │   ├── models/
│   │   │   ├── requests.py       # Pydantic request models
│   │   │   ├── responses.py      # Pydantic response models
│   │   │   └── game.py           # Game data models
│   │   └── utils/
│   │       ├── validation.py
│   │       └── session.py        # In-memory session store
│   ├── tests/
│   │   ├── unit/
│   │   └── integration/
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/
│   ├── app/
│   │   ├── page.tsx              # Page 1: Input
│   │   ├── analyze/
│   │   │   └── page.tsx          # Page 2: Results
│   │   └── export/
│   │       └── page.tsx          # Page 3: Export
│   ├── components/
│   │   ├── ScenarioInput.tsx
│   │   ├── RecommendationCard.tsx
│   │   ├── ExplanationPanel.tsx
│   │   ├── AssumptionSliders.tsx
│   │   ├── PayoffMatrix.tsx
│   │   └── OutcomeProbabilities.tsx
│   ├── lib/
│   │   ├── api.ts                # API client
│   │   └── types.ts              # TypeScript types
│   ├── styles/
│   │   └── globals.css
│   ├── package.json
│   └── next.config.js
│
├── docker-compose.yml              # Ollama service only
├── .env.example
└── README.md