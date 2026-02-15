# LLM model benchmark (8B Q8 vs 4B F16)

The project supports two GGUF models:

- **Qwen3-4B-Instruct-2507-F16.gguf** (4B parameters, F16) – default primary (fastest)
- **Qwen3-8B-Q8_0.gguf** (8B parameters, Q8 quantized) – default fallback

To see which is faster and succeeds on the same scenarios, run the benchmark.

## How to run

From the project root:

```bash
python -m backend.scripts.benchmark_llm_models
```

This runs each model in a separate process with the same three scenarios (short, medium, disambiguate), then prints a comparison of load time, average time per scenario, and success rate.

To benchmark only the current primary model (from `.env`):

```bash
python -m backend.scripts.benchmark_llm_models --current-only
```

Expect roughly 8–15 minutes total for the full comparison (each model runs three full analyses).

## Latest run (reference)

On a single run (your environment may differ):

| Model   | Load time | Avg scenario time | Success |
|--------|-----------|--------------------|--------|
| 8B-Q8  | 14.9 s    | 84.9 s             | 3/3    |
| 4B-F16 | 14.3 s    | 82.2 s             | 3/3    |

- **4B-F16** was slightly faster (~2.6 s per scenario) with the same success rate on these scenarios.
- Both classified correctly (e.g. prisoners_dilemma, nash_bargaining).

## Choosing the primary model

- **Current default:** 4B-F16 is primary (fastest); 8B-Q8 is fallback if 4B fails or for slightly better explanation quality.
- To use 8B as primary instead: set `WRAITH_PRIMARY_MODEL=Qwen3-8B-Q8_0.gguf` and `WRAITH_FALLBACK_MODEL=Qwen3-4B-Instruct-2507-F16.gguf` in `.env`.
- Re-run the benchmark on your machine to get numbers for your GPU/CPU.
