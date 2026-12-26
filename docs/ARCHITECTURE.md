# Architecture

One idea shapes the whole system: the language model works with words, and ordinary code does the mathematics.

```mermaid
flowchart TD
    Input["Text from the visitor"] --> Parse["1. Read: players, choices, numbers"]
    Parse --> Classify["2. Classify: which type of game"]
    Classify -->|"confidence below 0.6"| Help["Ask the language model"]
    Classify -->|"confidence 0.6 or more"| Solve
    Help --> Solve["3. Solve"]
    Solve --> Verify["4. Check the solution"]
    Verify --> Explain["5. Explain in plain words"]
    Explain --> Charts["6. Build the charts"]
    Charts --> Output["Result page"]

    classDef model fill:#fde9c8,stroke:#b7791f,color:#1a202c
    classDef code fill:#cfe8f3,stroke:#2b6cb0,color:#1a202c
    class Parse,Help,Explain model
    class Classify,Solve,Verify,Charts code
```

Orange steps use the hosted language model. Blue steps are code without a language model.

If the solvers cannot handle a situation, the language model may give an estimate instead. Such a result is labelled as an AI estimate and never as a checked solution.

## Backend (`backend/src`)

| Folder | What it does |
|--------|--------------|
| `api` | FastAPI routes, input checks, keys, rate limits, security headers, chart data |
| `llm` | Calls to the language model, prompts, time limits and the daily limit on requests |
| `game_theory` | The 35 game types and the rules that recognise them |
| `solvers` | One solver for each family of games |
| `verifiers` | Separate code that checks a solution after it was found |
| `core` | Runs the steps in order |
| `analytics` | Code for execution records. Nothing calls it today. |

**Solvers.** `matrix.py` and `zero_sum.py` handle two players who choose at the same time, `extensive.py` handles players who move one after the other, `signaling.py` handles hidden types, `bargaining.py`, `auction.py` and `cooperative.py` handle what their names say, and `nplayer.py` handles three or more players and large groups.

**Checks.** The verifier depends on the type of solution: no player gains by changing a choice alone (Nash equilibrium), backward induction (one after the other), equal payoffs across the choices in a mix (mixed strategies), beliefs and plans that fit together (signalling), and a split that gives each side at least what it has without a deal (bargaining). Where no such check applies, for example in auctions, the page shows no "Maths checked" label and the API reports `skipped`.

**Language model.** `llm/hf_serverless_provider.py` calls hosted Qwen models through the Hugging Face router. The order of the models is set in `backend/fly.toml`. The visitor's text is part of these calls, so it leaves the server. For work on your own machine, `WRAITH_LLM_PROVIDER=local` uses GGUF files instead. The live service does not use that.

**Memory.** Results are kept in the memory of the process for 60 minutes. There is no database for them. Rate limits are kept in memory too, unless `RATE_LIMIT_STORAGE` points to Redis.

## Frontend (`frontend/src`)

A Next.js site in TypeScript.

| Page | What it shows |
|------|---------------|
| `/` | The text box and the examples |
| `/results/[id]` | The recommendation, the board, the numbers that were read, the charts and the explanation |
| `/examples` | Six solved examples. They are saved in `src/data/solved-examples.json` and need no backend. |
| `/export/[id]` | The report as a PDF, made in the browser |

Numbers that were misread can be corrected on the results page. The backend then solves the game again without calling the language model.

## Saved examples

`scripts/build_solved_examples.py` takes six saved readings, runs the real solvers and writes the results to the frontend. A test fails when the saved results and the solvers disagree. Run the script again after a change to a solver:

```bash
python -m scripts.build_solved_examples
```

## More

[API.md](./API.md) lists the routes. [SECURITY.md](./SECURITY.md) says what is sent and what is kept. [DEPLOYMENT.md](./DEPLOYMENT.md) covers the live site.
