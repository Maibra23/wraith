# Wraith: Two End-to-End User Journeys (Non-Technical Walkthrough)

This document explains, step-by-step, what happens from the moment a user types a scenario into the Wraith frontend until they see the final recommendation and visualizations.

It uses two concrete scenarios:
1) A “two-player, simultaneous choice” situation (a classic payoff matrix game).
2) A “two-party negotiation with outside options (BATNA)” situation (a bargaining game).

You’ll see:
- The systems involved (frontend, backend, LLM, classifier, solver, verifier, visualization builder).
- What each system does in plain language.
- The exact files that implement each step.
- What gets displayed on the results screen and why.

---

## A. Pipeline Map (Whole System)

```mermaid
flowchart TD
  U[User types scenario] --> FE[Frontend (Next.js)]
  FE -->|POST /analyze/| API[Backend API (FastAPI)]
  API --> RL[Rate limiting + security headers + CORS]
  RL --> ENG[Analyzer engine]
  ENG --> PARSE[LLM Parse: scenario -> structured GameContext]
  PARSE --> CLASS[Rule-based Classification: pick game type + confidence]
  CLASS -->|if confidence < 0.60| DISAMB[LLM Disambiguation: choose between top candidates]
  CLASS -->|else| SOLVE[Deterministic Solve: math only]
  DISAMB --> SOLVE
  SOLVE --> VERIFY[Deterministic Verify: sanity-check equilibrium/solution]
  VERIFY --> EXPLAIN[LLM Explain: turn math into readable explanation]
  EXPLAIN --> ASSUME[LLM Surface Assumptions + sliders]
  ASSUME --> VIZ[Visualization Builder: choose visuals + build data]
  VIZ --> RESP[JSON response (AnalysisResponse)]
  RESP --> FE
  FE --> RES[Results page: cards + tabs + charts]
  RES --> EXP[Export page: PDF / JSON / Markdown]
```

Key principle (important):  
The LLM is used for language tasks (parsing, disambiguation, explanation). The actual “math” (equilibria, splits) is done by deterministic solvers (regular code).

---

## B. Systems Involved (What They Are, in Plain Words)

Frontend (the website you interact with)
- Purpose: Let you write your scenario, click Analyze, and then show the result and visuals.
- Key files:
  - Input page: `frontend/src/app/page.tsx`
  - API calls: `frontend/src/lib/api.ts`
  - Results page wrapper: `frontend/src/app/results/[sessionId]/page.tsx`
  - Results UI orchestration: `frontend/src/components/results/results-page-content.tsx`
  - Visualization tabs: `frontend/src/components/visualization/visualization-tabs.tsx`

Backend API (the server)
- Purpose: Receives your scenario, runs the analysis pipeline, returns a structured response the frontend can display.
- Key files:
  - API entry point: `backend/src/api/main.py`
  - Analyze routes: `backend/src/api/routes/analyze.py`
  - Dependency injection (wires components together): `backend/src/api/dependencies.py`
  - Session storage (temporary memory): `backend/src/utils/session.py`
  - Rate limiting: `backend/src/api/middleware/rate_limit.py`

Analyzer engine (the orchestrator / “conductor”)
- Purpose: Runs the pipeline in the right order: Parse → Classify → Solve → Verify → Explain.
- Key file: `backend/src/core/analyzer.py`

LLM service (the “language brain”)
- Purpose:
  - Parse your text into structured fields (players/actions/payoffs/etc.)
  - If classification is uncertain, pick the best game type among candidates
  - Explain the computed solution in plain language
  - Surface assumptions and adjustable sliders for “what-if” analysis
- Key files:
  - Orchestrator: `backend/src/llm/service.py`
  - Parse prompt: `backend/src/llm/prompts/parse.py`
  - Disambiguation prompt: `backend/src/llm/prompts/classify.py`
  - Explanation prompt: `backend/src/llm/prompts/explain.py`

Classification (the “what kind of situation is this?” step)
- Purpose: Determine which game model fits best (coordination, bargaining, auction, etc.).
- How it works:
  - First: rule-based checks (fast, deterministic)
  - Output: a confidence score 0.0–1.0 (a heuristic score, not a statistical interval)
  - If confidence is low (< 0.60), the LLM is asked to choose between the top candidates.
- Key file: `backend/src/game_theory/rules.py`

Solving (the “math engine”)
- Purpose: Compute equilibria/splits using deterministic algorithms.
- Key files:
  - Solver router/factory: `backend/src/solvers/factory.py`
  - Matrix games: `backend/src/solvers/matrix.py`
  - Bargaining: `backend/src/solvers/bargaining.py`

Verification (the “trust check”)
- Purpose: Confirm the computed solution is internally consistent (example: a Nash equilibrium really is stable).
- Key file: `backend/src/verifiers/equilibrium_verifier.py`

Visualizations (the “data for charts/tabs” step)
- Purpose: Convert the analysis output into visualization-friendly data structures.
- Key file: `backend/src/api/visualization_builder.py`

---

## C. The Data Shape (What Gets Sent and Returned)

1) Frontend sends (request body)
- Model: `backend/src/models/requests.py` (`AnalyzeRequest`)
- Fields:
  - scenario (text, 10–5000 characters)
  - language (optional; frontend currently sends only scenario)
  - privacy_mode (optional; frontend currently does not set it)

2) Backend returns (response body)
- Model: `backend/src/models/responses.py` (`AnalysisResponse`)
- Big pieces:
  - classification: game type + confidence + “why”
  - solution: recommended strategy + equilibrium (strategies/payoffs/type)
  - explanation: readable reasoning (markdown-like sections)
  - interactive_params: sliders for “what-if”
  - visualization: list of visualization objects (tabs in UI)
  - metadata: processing time + model used + verification flag

---

## D. Scenario 1 (Matrix Game): “Price War” with Explicit Payoffs

### D1) What the user types (simple but complete)

Scenario text (user input):

“Two coffee shops (A and B) choose prices at the same time.

Each can choose:
- Keep Price High
- Cut Price

Payoffs (A profit, B profit):
- If both Keep Price High: A gets 5, B gets 5
- If A cuts and B keeps high: A gets 8, B gets 1
- If A keeps high and B cuts: A gets 1, B gets 8
- If both Cut Price: A gets 2, B gets 2”

Why this is “good input”:
- It explicitly gives the numbers needed for a payoff matrix.
- The solver can compute a stable outcome.

Frontend systems involved (right now):
- Text input UI: `frontend/src/components/input/scenario-input.tsx`
- Analyze button triggers request: `frontend/src/lib/api.ts` (`analyzeScenario`)
- Page logic: `frontend/src/app/page.tsx`

### D2) The frontend sends your text to the backend

Network call (behind the scenes):
- POST `http://<API_URL>/analyze/`
- Body: `{ "scenario": "<your text>" }`

Files:
- Frontend call: `frontend/src/lib/api.ts`
- Backend route: `backend/src/api/routes/analyze.py` (`analyze_scenario`)

### D3) The backend guards and plumbing (before “analysis”)

Purpose (non-technical):
- Protects the server from abuse and allows the frontend to call it safely.

Systems:
- Rate limiting: `backend/src/api/middleware/rate_limit.py`
- CORS (allow frontend to call backend): `backend/src/api/main.py`
- Security headers + optional API key auth: `backend/src/api/main.py` and `backend/src/api/middleware/auth.py`

### D4) Parsing (LLM): Turning your words into structured fields

What “parsing” means:
The model reads your text and outputs a structured JSON object (players, actions, payoffs, timing, etc.).

Files:
- Orchestrator: `backend/src/llm/service.py` (`parse_scenario`)
- Prompt rules (important constraints like “don’t invent payoffs”): `backend/src/llm/prompts/parse.py`

Example of what the system tries to extract (simplified):
- Players: Coffee Shop A, Coffee Shop B
- Actions: { A: [Keep High, Cut], B: [Keep High, Cut] }
- Payoffs: a list that contains the values for each outcome
- Timing: simultaneous
- Information: complete

Important note:
If payoffs are NOT explicit, the matrix solver may not be able to build a complete payoff matrix and will fail. That’s why we included explicit numbers.

### D5) Classification (Rules + Confidence)

What classification means:
The system decides “what kind of game is this?” so it can pick the right solver and visuals.

How confidence works (simple explanation):
- The classifier uses rules like “two players, simultaneous, two actions each” + keyword hints.
- It produces a score 0.0–1.0.
- This is a heuristic confidence score (not a statistical confidence interval).

How confidence is calculated (what the system actually does, simplified):
- Start with a “base confidence” from the first matching rule (example: 0.80)
- Add two reality-checks:
  - Keyword match score (does the text contain typical words for that game?)
  - Structural feature score (timing/information/player count/outside options)
- Combine them into one score:
  - adjusted_confidence = base_confidence*0.6 + keyword_score*0.2 + feature_score*0.2
  - File: `backend/src/game_theory/rules.py` (see `GameClassifier.classify`)

Files:
- Rule classifier: `backend/src/game_theory/rules.py`
- Analyzer threshold and optional LLM disambiguation: `backend/src/core/analyzer.py` (threshold is 0.60)

What you see in the UI:
- A game type badge and a confidence percent:
  - UI: `frontend/src/components/results/game-type-badge.tsx`
  - The badge tooltip shows the classifier’s reasoning text.

### D6) Solving (Deterministic Math)

What solving means:
Now the system does the math to find stable outcomes (equilibria).

Files:
- Solver routing: `backend/src/solvers/factory.py`
- Matrix solving algorithm: `backend/src/solvers/matrix.py`
- Payoff matrix building (requires complete payoffs): `backend/src/solvers/payoff_matrix.py`

What it computes:
- Pure Nash equilibria (stable action pairs)
- If no pure equilibrium exists (for 2×2), it can compute a mixed equilibrium

Plain-English meaning of “Nash equilibrium”:
- It’s a “no regrets” outcome: after both sides choose, neither side can improve their result by changing their choice alone.

### D7) Verification (Deterministic Check)

What verification means:
It checks the equilibrium is truly stable (no player can do better by changing alone).

Files:
- Verifier wrapper: `backend/src/verifiers/equilibrium_verifier.py`

What you see:
- “Verified” badge in the recommendation card if verification passed:
  - UI: `frontend/src/components/results/recommendation-card.tsx`

### D8) Explanation + Assumptions (LLM)

Explanation:
The LLM takes the solved result and writes a structured explanation (headers like “Situation Summary”, “Recommended Action”, etc.).

Assumptions + sliders:
The LLM also lists assumptions and suggests parameters you might adjust (what-if analysis).

Files:
- Explanation: `backend/src/llm/service.py` (`explain_solution`)
- Explanation prompt template: `backend/src/llm/prompts/explain.py`
- Assumptions surfacing: `backend/src/llm/service.py` (`surface_assumptions`)

Explanation output must follow the mandatory writing style: clear prose, no symbolic separators (dashes as structure, decorative characters, angle brackets), analytical but accessible tone. The prompt in `explain.py` enforces this.

What you see:
- Explanation panel that renders markdown-like headers and bold text:
  - UI: `frontend/src/components/results/explanation-panel.tsx`
- Sliders for refinement:
  - UI: `frontend/src/components/results/assumption-sliders.tsx`

### D9) Visuals (Tabs)

The backend chooses visuals based on the game type and solution.

Files:
- Backend builder: `backend/src/api/visualization_builder.py`
- Frontend renderer: `frontend/src/components/visualization/visualization-tabs.tsx`

For a classic 2×2 matrix game, you typically get:
- Matrix (payoff table): `frontend/src/components/visualization/payoff-matrix.tsx`
- Bar chart (equilibrium payoffs): `frontend/src/components/visualization/payoff-chart.tsx`
- Mixed-strategy tab if needed: `frontend/src/components/visualization/strategy-simplex.tsx`

What the user sees:
Tabs like “Matrix”, “Chart”, and sometimes “Mixed Strategy”, each with a short caption.

---

## E. Scenario 2 (Bargaining Game): “Salary Negotiation” with BATNAs

### E1) What the user types (simple but complete)

Scenario text (user input):

“I’m negotiating salary with an employer.
- If I walk away, I can take another job at 50k (my backup option).
- If the employer walks away, they lose time and pay recruiting costs (estimate 5k cost).
- If we agree, the total ‘value’ to split is roughly 70k of benefit (my salary + their value of filling the role).

We go back and forth making offers (negotiation).”

Why this is “good input”:
- It includes outside options (BATNAs), which the bargaining solver needs.

### E2) Parsing (LLM) extracts outside options

Files:
- `backend/src/llm/service.py` + `backend/src/llm/prompts/parse.py`

Example extracted concept (simplified):
- outside_options might look like:
  - player_1 (you): 50000
  - player_2 (employer): 5000

### E3) Classification (Rules + Confidence, plus possible LLM disambiguation)

The rule-based classifier has a specific “bargaining with BATNA” rule:
- File: `backend/src/game_theory/rules.py` (`rule_bargaining_with_batna`)
- It returns a high initial confidence (e.g. 0.85) and then adjusts it based on keyword + structure matches.

If the confidence ends up below 0.60, the Analyzer asks the LLM to choose between the top candidates (example: “nash_bargaining” vs “ultimatum_game”).
- Threshold logic: `backend/src/core/analyzer.py`
- LLM disambiguation prompt: `backend/src/llm/prompts/classify.py`

What you see:
- The game type badge shows “Nash Bargaining” (or similar) and a confidence percent.
- The tooltip explains why.

### E4) Solving (Deterministic Nash Bargaining)

Files:
- Routing: `backend/src/solvers/factory.py`
- Bargaining solver: `backend/src/solvers/bargaining.py`

What it computes (plain language):
- It finds a “fair” split that accounts for both parties’ fallback options (BATNAs) and relative bargaining power.
- If no deal is possible (surplus ≤ 0), it returns a no-deal outcome (each gets their BATNA).

Plain-English meaning of “BATNA”:
- Your BATNA is your “best backup plan” if no agreement is reached.
- In negotiation terms: a stronger backup plan usually means you can demand a better deal.

### E5) Verification

For bargaining, it verifies the split respects reservation values and basic constraints.
- Wrapper: `backend/src/verifiers/equilibrium_verifier.py`

### E6) Visuals you’ll see (Bargaining)

Backend builder:
- `backend/src/api/visualization_builder.py` builds:
  - Pareto frontier plot (feasible outcomes + recommended point)
  - Bar chart of the split
  - If it’s ultimatum/alternating-offers, it can also add a game tree

Frontend visual components:
- Pareto frontier: `frontend/src/components/visualization/pareto-frontier.tsx`
- Bar chart: `frontend/src/components/visualization/payoff-chart.tsx`
- Game tree (if applicable): `frontend/src/components/visualization/game-tree.tsx`

What the user sees:
- A “Bargaining Space / Pareto Frontier” tab that visually shows:
  - Disagreement point (what happens if no deal)
  - Feasible points (possible deals)
  - The recommended deal point

Plain-English meaning of “Pareto frontier”:
- It’s the set of “best possible deals” where you can’t improve one side without hurting the other.

---

## F. What “Refine” (Sliders / What-If) Does

What the user does:
- On the results page, adjust sliders (example: bargaining power, risk tolerance, BATNA changes).

Frontend:
- Sliders UI: `frontend/src/components/results/assumption-sliders.tsx`
- Sends request: `frontend/src/lib/api.ts` (`refineAnalysis`)

Backend:
- Route: `backend/src/api/routes/analyze.py` (`refine_analysis`)
- Engine: `backend/src/core/analyzer.py` (`refine`)
- It re-solves and re-explains using the updated parameters, while keeping the original parsed context and classification (unless fields changed).

What the user sees:
- The recommendation, visuals, and explanation update to match the new assumptions.

---

## G. Export (Sharing Results)

Purpose:
- Save or share the result as PDF / JSON / Markdown.

Frontend pages:
- Export route: `frontend/src/app/export/[sessionId]/page.tsx`
- Export UI: `frontend/src/components/export/export-page-content.tsx`

---

## H. Important “Truths” About Confidence and Reliability

Classification confidence (0.0–1.0):
- It’s a practical score derived from:
  - Which rule matched (base confidence)
  - Keyword match score
  - Structural feature match score
- It is NOT a statistical confidence interval.
- If confidence is low (< 0.60), the LLM is used to pick the best label among a few candidates (still constrained to those candidates).

Math reliability:
- The equilibrium/split is computed by deterministic code.
- Verification is also deterministic.
- The LLM is used to explain, not to “do the math.”

---

## I. Quick “What You’ll See on the Results Page” (In Human Terms)

1) Game type badge:
- “This looks like a Coordination Game / Nash Bargaining / etc.”
- Shows a confidence percent and a tooltip explanation.
- File: `frontend/src/components/results/game-type-badge.tsx`

2) Recommendation card:
- One main action + expected outcome.
- Shows “Verified” if math verification passed.
- File: `frontend/src/components/results/recommendation-card.tsx`

3) Visualization tabs:
- Tabs like Matrix / Chart / Pareto Frontier / Game Tree / Timeline / Mixed Strategy.
- File: `frontend/src/components/visualization/visualization-tabs.tsx`

4) Explanation:
- Structured sections (Situation Summary, Recommended Action, Expected Outcome, Caveats).
- File: `frontend/src/components/results/explanation-panel.tsx`

5) Sliders (What-if analysis):
- Lets you adjust key assumptions and re-run analysis quickly.
- File: `frontend/src/components/results/assumption-sliders.tsx`

---

## J. Mini Glossary (Quick Definitions)

Confidence (the percent shown next to the game type):
- A practical “how sure we are” score based on pattern-matching + structure.
- Not a statistical confidence interval; it’s meant for transparency and UX.

Equilibrium (the stable outcome shown in the recommendation card):
- The model’s prediction of what both sides will do if they act in their own interest.

Verified:
- A deterministic check passed (example: the equilibrium really is stable in the payoff matrix).

Visualization tabs:
- Different views of the same result (matrix, chart, pareto frontier, game tree, etc.).

---

## K. Recent Improvements (System Enhancements)

This section documents improvements made to parsing, classification, solving, and user experience.

### K1) Parsing Improvements

**File:** `backend/src/llm/prompts/parse.py`

Fixes and enhancements:
- **Consistent outcome format examples:** Fixed few-shot examples to use the required "Action1, Action2" format for outcomes instead of single action names.
- **Scale guidance for qualitative payoffs:** Added clear ordinal ranking guidance (0-10 scale with meanings: 10=best, 0=worst) to help the LLM maintain consistent relative rankings.
- **Multi-player payoff guidance:** Added explicit instructions for 2, 3, and 4+ player payoff outcome formats.

Example guidance added:
```
* 10 = best possible outcome for that player
* 7-9 = good outcome
* 4-6 = neutral/acceptable outcome
* 1-3 = poor outcome
* 0 = worst possible outcome
```

### K2) BATNA (Best Alternative to Negotiated Agreement) Warning System

**What it is:**
BATNA is your "backup option" if negotiations fail. Previously, invalid BATNA values were silently converted to 0.0. Now the system warns users when this happens.

**Files changed:**
- `backend/src/models/game.py` - Added `coercion_warnings` field and `detect_coercion_warnings` validator
- `backend/src/models/responses.py` - Added `warnings` field to `AnalysisResponse`
- `backend/src/api/routes/analyze.py` - Surfaces warnings in API response

**Example warning:**
```
BATNA (best alternative if no deal) for player_1 was 'unknown' (non-numeric);
defaulted to 0.0 — specify a number for accurate analysis
```

### K3) Explanation Quality (Concept Definitions)

**File:** `backend/src/llm/prompts/explain.py`

Added a glossary of game theory terms with parenthetical definitions. When the LLM first introduces a concept, it includes a plain-language explanation.

Example definitions:
- **BATNA:** "(best alternative to negotiated agreement — your backup option if no deal is reached)"
- **Equilibrium:** "(a stable outcome where no player wants to unilaterally change their strategy)"
- **Nash equilibrium:** "(where each player's strategy is the best response to what others are doing)"
- **Dominant strategy:** "(the best choice regardless of what the other party does)"
- **Pareto optimal:** "(an outcome where no one can be made better off without making someone else worse off)"
- **Zero-sum:** "(one player's gain equals another's loss — the pie is fixed)"
- **Mixed strategy:** "(randomly choosing between actions with specific probabilities)"

### K4) Classification Rules Expansion

**File:** `backend/src/game_theory/rules.py`

Added four new classification rules with proper priorities:

| Rule | Priority | Detects |
|------|----------|---------|
| `rule_alternating_offers_pattern` | 92 | Back-and-forth negotiation (Rubinstein) |
| `rule_centipede_pattern` | 73 | Take-or-pass with growing pot |
| `rule_coalition_pattern` | 72 | Coalition/voting/cost-sharing games |
| `rule_classic_2x2_pattern` | 55 | Chicken, Matching Pennies, Deadlock, Harmony |

**Keywords added to `definitions.py`:**
- **Prisoner's Dilemma:** "arms race", "price war", "social dilemma"
- **Stag Hunt:** "assurance game", "team project", "collective effort"
- **Auctions:** "bidder", "bidders", "tender", "procurement", "rfp"
- **Coalition games:** "joint venture", "partnership", "consortium", "alliance", "merger"
- **Signaling:** "certification", "qualification", "credentials"

### K5) Solver Coverage Expansion

**Extended solvers:**

| Solver | New Game Types |
|--------|----------------|
| `ExtensiveFormSolver` | CENTIPEDE, TRUST_GAME |
| `BargainingSolver` | DIVIDE_DOLLAR, KALAI_SMORODINSKY |
| `AuctionSolver` | COMMON_VALUE_AUCTION |

**File:** `backend/src/solvers/factory.py`

Added fallback routing for game types without dedicated solvers:
- Repeated games (Grim Trigger, Tit-for-Tat) → Matrix solver (single-round analysis)
- Multi-player games (Public Goods, Commons) → Matrix solver (2-player approximation)
- Signaling games (Beer-Quiche, Job Market) → Extensive form solver

Helpful error messages now include supported game categories when a type cannot be solved.

### K6) User-Friendly Error Messages

**File:** `backend/src/api/routes/analyze.py`

Improved error messages with diagnostic guidance:

| Error Pattern | User-Friendly Message |
|---------------|----------------------|
| "No equilibrium found" | Explains this may happen with mixed strategies, incomplete payoffs, or misclassification |
| "Bargaining requires outside_options" | Explains BATNA concept and how to specify fallback options |
| "must have at least 2 players" | Notes that game theory requires multiple decision-makers |

### K7) How These Improvements Affect Your Analysis

**Before improvements:**
- Invalid BATNA values silently became 0.0
- Game theory terms used without explanation
- Some game types had no dedicated solver

**After improvements:**
- Warnings explain when assumptions were made (e.g., "BATNA defaulted to 0.0")
- Terms like "equilibrium" include plain-language definitions
- More game types route to appropriate solvers with fallback support
- Error messages guide users toward fixing their scenario

