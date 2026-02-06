# Wraith – Strategic Decision Intelligence

Wraith is a game-theory analysis tool that turns natural-language scenarios into clear strategic recommendations. Describe a competitive situation; get optimal strategies and explanations backed by deterministic solvers and optional LLM parsing.

## Features

- **Natural language input** – Describe negotiations, pricing, or strategic dilemmas in plain English (or Swedish).
- **Game classification** – Automatic identification of game type (e.g. Nash bargaining, prisoner’s dilemma, auctions).
- **Deterministic solvers** – Equilibria and solutions computed by code, not the LLM, for reliability.
- **Explanations** – Plain-language reasoning, assumptions, and tradeoffs.
- **Interactive refinement** – Adjust parameters (e.g. bargaining power) and re-run analysis.
- **Visualizations** – Payoff matrices, charts, and game trees where applicable.
- **Export** – Download results as PDF.

## Quick start

See **[docs/QUICKSTART.md](docs/QUICKSTART.md)** for prerequisites, backend and frontend setup, and Docker usage.

## Screenshots / demo

*Add a short GIF or screenshot of the home page and results page here.*

## Tech stack

| Layer      | Technology                          |
|-----------|--------------------------------------|
| Backend   | Python 3.10+, FastAPI, Pydantic      |
| LLM       | Hugging Face Inference API (configurable) |
| Frontend  | Next.js 14+, React, TypeScript, Tailwind |
| Testing   | pytest, Playwright                    |
| Deployment| Docker, docker-compose               |

## Project structure

```
wraith/
├── backend/          # FastAPI API, solvers, LLM integration
├── frontend/         # Next.js app
├── docs/             # QUICKSTART, API, ARCHITECTURE, etc.
├── specs/            # Specifications (source of truth)
└── docker-compose.yml
```

## Documentation

- [Quick start](docs/QUICKSTART.md) – Run locally or with Docker
- [API reference](docs/API.md) – Endpoints, request/response shapes, errors
- [Architecture](docs/ARCHITECTURE.md) – System diagram, components, data flow

## Contributing

See **[docs/CONTRIBUTING.md](docs/CONTRIBUTING.md)** for contribution guidelines (or create that file and link it here).

## License

See the [LICENSE](LICENSE) file in this repository (or specify your license).
