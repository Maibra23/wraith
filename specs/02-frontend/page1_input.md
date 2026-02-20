# Page 1: Input Specification

<!-- Specification for scenario input page -->

**Route:** `/` (frontend `src/app/page.tsx`)

**Purpose:** User enters a natural-language scenario and submits for analysis.

**Key behavior:**
- Large textarea for scenario (min 10 chars; validated on submit).
- Optional example/template cards to prefill scenario (e.g. salary negotiation).
- "Analyze" button triggers `POST /analyze/` via `analyzeScenario()` in `src/lib/api.ts` (timeout 300 s).
- On success, redirect to `/results/[sessionId]` with returned `analysis_id`.
- Loading state and progress indication while analysis runs.
- Error handling: validation errors, timeouts, 5xx; user can retry.

**Components:** Input area, example cards, analyze button, progress/loading. See `frontend/src/app/page.tsx` and design_system.md for styling.
