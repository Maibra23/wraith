# Results Page: Structure, Design, and Improvement Guide

This document describes how the results page is structured and designed, lists all game types and categories with examples, identifies weaknesses, and recommends animations by stage with rationale.

---

## 1. Page structure and layout

### 1.1 Overall hierarchy

The results page is a single scrollable view with no persistent header. It uses:

- **Shell:** `min-h-screen bg-background` with fixed top controls (back, export).
- **Main:** `main.pt-12` with a single `Container` (`max-w-4xl mx-auto`, `space-y-10`, `pt-14`).
- **Sections:** Four numbered content blocks (1–4) plus an optional warnings block. Each block is wrapped in `RevealSection` (scroll-triggered animation).

Order of sections:

| # | Section            | Purpose |
|---|--------------------|--------|
| 1 | Recommendation     | Hero: game type, main recommendation, equilibrium, expected outcome, confidence, verification |
| 2 | Visualizations     | Primary/secondary/advanced viz (tabs/accordion); e.g. matrix, tree, Pareto, bar |
| 3 | Explanation        | Six-part explanation + assumptions (collapsible sections) |
| 4 | What-if Explorer   | Sliders to adjust parameters and re-run analysis; shows payoff deltas |
| — | Warnings (optional)| Pipeline warnings in an amber card when present |

### 1.2 Fixed controls

- **Left:** Back button (Link to `/`) — ghost icon button.
- **Right:** Export menu (PDF, JSON, Markdown) with tooltip. Both are `pointer-events-auto` inside a `pointer-events-none` bar so they do not block page interaction.

### 1.3 States

- **Loading:** Skeleton placeholders (four blocks) and back button only; no export.
- **Error:** Centered message + Retry button; no sections.
- **Success:** Full four sections + optional warnings; data comes from cache or GET `/api/analyze/{sessionId}`.

---

## 2. Section-by-section design

### 2.1 Section 1 — Recommendation

**Components:** `GameTypeBadge`, `RecommendationCard`.

**GameTypeBadge**

- Shows: formatted `primary_classification` (e.g. "Prisoners Dilemma"), confidence percentage, info icon.
- Tooltip: `reasoning` or fallback text.
- Style: rounded border, secondary badge, muted percentage.

**RecommendationCard (GlassCard)**

- **Header row:** "Recommendation" (h2) + verification badge (Verified / Failed / Not verified; optional scope tooltip).
- **Main copy:** `recommended_strategy` — large, medium weight.
- **Equilibrium block:** Label "Equilibrium" + row of chips: for each player, `player → action → payoff`; plus equilibrium type (e.g. Nash, mixed).
- **Expected outcome:** Label + formatted text; if backend sends "Expected payoffs: {p1: 4, p2: 4}", it is parsed and shown as "p1: 4 · p2: 4".
- **Confidence:** Label, percentage number, and a gradient progress bar (primary → blue) filling to `confidence * 100`%.

**Data used:** `classification` (primary_classification, confidence, reasoning), `solution` (recommended_strategy, expected_outcome, equilibrium), `metadata` (verification_passed, verification_status, verification_scope).

### 2.2 Section 2 — Visualizations

**Components:** Section heading ("2 Visualizations", optional "N of M"), `VisualizationTabs`.

**Heading**

- Number badge (2) in circle, "Visualizations", and when multiple: "(visible of total)" from `onCountChange`.

**VisualizationTabs**

- **Input:** `data` (array of viz objects), `equilibrium` (for highlighting).
- **Logic:** Normalises single vs array; filters out `type: "none"`; can inject a bar chart from equilibrium payoffs if none present; sorts by priority (primary → secondary → advanced).
- **Rendering:** One primary viz by default; secondary in "Show more" accordion; advanced behind "Show advanced visualizations". Tab labels come from `TYPE_LABELS` (Matrix, Chart, Game Tree, Pareto Frontier, Timeline, Probability Distribution (Advanced), Shapley Values, Bidding Strategy).
- **Viz types:** matrix, bar, game_tree, pareto_frontier, timeline, strategy_simplex, shapley_breakdown, bid_strategy. Each type maps to a dedicated component (PayoffMatrix, LazyPayoffChart, GameTree, ParetoFrontier, StrategyTimeline, StrategySimplex, ShapleyBreakdown, BidStrategyChart).

**Data used:** `visualization[]`, `solution.equilibrium`.

### 2.3 Section 3 — Explanation

**Components:** Section heading ("3 Explanation"), `ExplanationPanel` (GlassCard).

**Heading**

- Number badge (3), "Explanation".

**ExplanationPanel**

- **Card title:** "Details" (h3).
- **Six fixed sections:** Situation Summary, Recommended Action, Opponent's Perspective, Expected Outcome, Key Insights, Important Caveats. Each has an icon, accent colour, and expand/collapse; empty sections show "No content for this section."
- **Assumptions:** Optional list after the six; icon + bullet list. Copy button only on sections with content.
- **Rendering:** Lightweight markdown (###, -, **) per section.

**Data used:** `explanation` (summary, action, opponent_perspective, outcome, insights, caveats, assumptions).

### 2.4 Section 4 — What-if Explorer

**Components:** Section heading ("4 What-if Explorer"), description paragraph, `AssumptionSliders`.

**Heading + copy**

- Number badge (4), "What-if Explorer", and one line: "Change an assumption and see how the outcome shifts."

**AssumptionSliders**

- **Input:** `parameters` (Record of InteractiveParam: current, min, max, step, label), `onRefine`, `isRefining`, `previousEquilibrium`, `currentEquilibrium`.
- **Behaviour:** One slider per parameter; "Refine analysis" (or similar) triggers `onRefine(values)`; while refining, UI can show loading state.
- **After refine:** If `previousEquilibrium` and `currentEquilibrium` differ, a "Impact of parameter changes" block shows payoff deltas and optional strategy change callout.

**Data used:** `interactive_params`, `solution.equilibrium`; refine uses POST `/api/analyze/{sessionId}/refine` and then updated full result.

### 2.5 Warnings block

- Rendered only when `warnings.length > 0`.
- GlassCard with amber border/background, AlertTriangle icon, "Analysis Warnings" title, list of warning strings.

---

## 3. Game types and categories (with examples)

The backend supports many game types; the results page is generic and does not change layout by type. What changes per type is: classification label, solution content, which visualizations exist, and sometimes interactive_params. Below, categories and types are listed with how they typically appear on the results page.

### 3.1 Classic 2×2 games

| Game type              | Example classification | Typical recommendation | Typical visualizations | Notes |
|------------------------|------------------------|------------------------|------------------------|-------|
| prisoners_dilemma      | Prisoners Dilemma 85%  | "Defect" (or cooperate in repeated) | Matrix (primary), Chart (secondary), Probability Distribution (advanced if mixed) | Dominant strategy or Nash; verification often "verified" for pure Nash. |
| chicken                | Chicken 82%            | One of the two pure Nash actions     | Matrix, Chart, Simplex if mixed                         | Two pure equilibria possible. |
| stag_hunt              | Stag Hunt 78%          | "Stag" or "Hare" depending on risk   | Matrix, Chart                                          | Coordination vs risk. |
| battle_of_sexes        | Battle Of Sexes 75%   | One of the two coordination outcomes | Matrix, Chart                                          | Two pure Nash. |
| matching_pennies       | Matching Pennies 80%   | Mixed strategy (e.g. 50/50)          | Matrix, Chart, Simplex (advanced)                      | No pure Nash; mixed only. |
| deadlock               | Deadlock 88%          | Dominant strategy (often "Defect")    | Matrix, Chart                                          | Single dominant equilibrium. |
| harmony                | Harmony 90%            | Mutual cooperation (dominant)         | Matrix, Chart                                          | Both players same best action. |
| coordination           | Coordination 77%       | One of the Pareto coordination points | Matrix, Chart                                          | Multiple Nash; focal point. |

Example for **Prisoners Dilemma**: Section 1 shows "Prisoners Dilemma" badge and high confidence; Recommendation "Defect"; Equilibrium row "player_1 Defect → 3, player_2 Defect → 3" and "Nash"; Expected outcome "player_1: 3 · player_2: 3"; Verification "Verified". Section 2 shows payoff matrix (with "Recommended" cell) and bar chart. Section 3 has six explanation parts + assumptions. Section 4 may have no sliders if no interactive_params.

### 3.2 Bargaining games

| Game type              | Example classification | Typical recommendation | Typical visualizations | Notes |
|------------------------|------------------------|------------------------|------------------------|-------|
| nash_bargaining        | Nash Bargaining 88%   | Split or counter-offer (e.g. 55/45)  | Pareto Frontier (primary), Chart (secondary)            | BATNAs and surplus. |
| ultimatum_game         | Ultimatum Game 85%    | Accept/reject or offer amount        | Game Tree (primary), Chart (secondary)                  | Proposer/responder. |
| alternating_offers     | Alternating Offers 82%| Offer sequence or acceptance threshold| Game Tree or Pareto, Chart                              | Multi-round offers. |
| divide_dollar          | Divide Dollar 90%     | Division (e.g. 50/50 or Nash split)  | Pareto Frontier, Chart                                  | Simple bargaining. |
| kalai_smorodinsky      | Kalai Smorodinsky 80%| KS solution split                    | Pareto Frontier, Chart                                  | Alternative to Nash bargaining. |

Example for **Nash Bargaining**: Recommendation might be "Counter-offer at $58k with flexibility"; Expected outcome "Settlement around $56–58k"; equilibrium type "bargaining_solution". Section 2: Pareto frontier (primary) with disagreement and solution point, then bar chart. Explanation and What-if (if BATNA or surplus sliders exist) follow.

### 3.3 Sequential games

| Game type              | Example classification | Typical recommendation | Typical visualizations | Notes |
|------------------------|------------------------|------------------------|------------------------|-------|
| stackelberg            | Stackelberg 85%       | Leader quantity/price; follower best response | Game Tree or Matrix (advanced) | Leader-follower. |
| centipede              | Centipede 80%         | Take at a given node (SPE)            | Game Tree (primary), Chart (secondary)                  | Backward induction. |
| trust_game             | Trust Game 78%        | Send/return amounts                   | Game Tree, Chart                                        | Trust and reciprocity. |
| entry_deterrence       | Entry Deterrence 82% | Enter or stay out; incumbent response | Game Tree, Chart                                        | Entry game. |

Example for **Ultimatum Game**: Recommendation "Offer 40% to responder" or "Accept if offer ≥ 30%"; Game Tree primary (with equilibrium path), then bar. Equilibrium may show strategies per node.

### 3.4 Repeated games

| Game type                      | Example classification | Typical recommendation | Typical visualizations | Notes |
|--------------------------------|------------------------|------------------------|------------------------|-------|
| repeated_prisoners_dilemma     | Repeated Prisoners Dilemma 80% | "Tit-for-tat" or "Grim trigger" | Timeline (primary), Stage Matrix (secondary) | No bar by default (redundant). |
| grim_trigger                   | Grim Trigger 75%       | Cooperate until defect; then always defect | Timeline, Matrix                                | Trigger strategy. |
| tit_for_tat                    | Tit For Tat 78%        | Mirror opponent's last action           | Timeline, Matrix                                | Forgiving. |
| forgiving_tit_for_tat         | Forgiving Tit For Tat 72% | Like TFT with forgiveness              | Timeline, Matrix                                | More forgiving. |

Example: Section 2 shows Strategy Timeline (rounds × players) as primary; secondary can show stage game matrix.

### 3.5 Multi-player / public goods

| Game type              | Example classification | Typical recommendation | Typical visualizations | Notes |
|------------------------|------------------------|------------------------|------------------------|-------|
| public_goods            | Public Goods 75%      | Contribute amount or threshold         | Matrix (if 2×2 reduction), Chart                 | N players. |
| tragedy_of_commons     | Tragedy Of Commons 80%| Restrain use or quota                  | Matrix, Chart                                     | Overuse. |
| volunteer_dilemma      | Volunteer Dilemma 78% | Volunteer or free-ride                | Matrix, Chart                                     | One volunteer. |
| minority_game          | Minority Game 70%    | Choice to be in minority              | Matrix/Chart if supported                         | Minority wins. |

### 3.6 Signaling games

| Game type              | Example classification | Typical recommendation | Typical visualizations | Notes |
|------------------------|------------------------|------------------------|------------------------|-------|
| beer_quiche             | Beer Quiche 82%       | Signal (e.g. Beer) or pool             | Game Tree (primary) with belief labels on edges   | Beliefs on tree. |
| job_market_signaling    | Job Market Signaling 78% | Education/signal level               | Game Tree, Chart                                   | Education as signal. |
| cheap_talk              | Cheap Talk 75%        | Message and action                    | Game Tree, Chart                                  | Costless signal. |

Example: Game Tree edges can show belief_label (e.g. "P(Strong|Beer) = 0.8") and belief_probability for colour.

### 3.7 Auction games

| Game type                | Example classification | Typical recommendation | Typical visualizations | Notes |
|--------------------------|------------------------|------------------------|------------------------|-------|
| first_price_auction      | First Price Auction 85% | Bid below value (shading)            | Bar (primary), Probability Distribution (advanced) | Optimal bid. |
| second_price_auction    | Second Price Auction 88% | Truthful bid (dominant)              | Bar, Simplex (advanced)                             | Vickrey. |
| all_pay_auction         | All Pay Auction 75%   | Bid strategy (all pay)               | Bar, Simplex                                         | All pay. |
| common_value_auction    | Common Value Auction 78% | Winner's curse adjustment           | Bar, Bid Strategy chart if supported                | Common value. |

Example: Section 2 shows bar chart of equilibrium payoffs or bid strategy; advanced can show mixed/Simplex.

### 3.8 Cooperative / coalition games

| Game type              | Example classification | Typical recommendation | Typical visualizations | Notes |
|------------------------|------------------------|------------------------|------------------------|-------|
| coalition_game          | Coalition Game 80%   | Coalition structure and split        | Shapley Values (primary), Bar (advanced)           | Shapley allocation. |
| cost_sharing_game       | Cost Sharing Game 78%| Cost allocation (e.g. Shapley)        | Shapley Breakdown, Bar                              | Fair share. |
| voting_game             | Voting Game 75%      | Voting power / power index           | Shapley Breakdown, Bar                              | Power distribution. |

Example: Section 1 recommendation might be "Shapley allocation: P1 40%, P2 35%, P3 25%"; Section 2 primary is Shapley breakdown, bar only in advanced.

---

## 4. Identified weaknesses

### 4.1 Layout and hierarchy

- **No sticky nav or section anchors:** Long pages (many viz tabs, long explanation) have no quick jump to "Recommendation" or "Explanation". Adding anchor links or a minimal progress/nav would help.
- **Numbered badges (1–4) are present but not interactive:** They could double as in-page links or show progress on scroll.
- **Warnings at bottom:** Important warnings appear after all content; consider a compact sticky banner or moving warnings above the fold when present.

### 4.2 Loading and transitions

- **Loading state is generic:** Four identical skeletons do not reflect the real section structure (recommendation vs viz vs explanation vs sliders). Section-shaped skeletons would feel more coherent.
- **No transition from loading → content:** Data swap is instant; a short fade or stagger when replacing skeletons would smooth the experience.
- **Refine has no optimistic or transition feedback:** After "Refine", the whole result set is replaced; a brief transition or highlight on changed parts (e.g. recommendation or payoff deltas) would clarify what changed.

### 4.3 Explanation and readability

- **All six explanation sections always visible:** For long LLM output this can be overwhelming. Consider "Expand all / Collapse all" or defaulting some sections (e.g. Caveats) collapsed.
- **No reading progress or estimated time:** Long explanations could show a simple "X min read" or progress.
- **Assumptions as a flat list:** Long assumption strings (with Impact/If wrong) are one block; splitting or truncating with "Show more" could help.

### 4.4 Visualizations

- **Tab/accordion labels are technical:** "Probability Distribution (Advanced)" and "Strategy Simplex" may confuse non-experts; optional short descriptions or tooltips would help.
- **Empty secondary/advanced:** When there is only one viz, the "Show more" area is empty; hiding the accordion when there are no secondary items would reduce clutter.
- **No explicit "recommended" in game tree:** Matrix has "Recommended" cell; tree could emphasise the equilibrium path more (e.g. label or colour legend).

### 4.5 Responsiveness and density

- **Equilibrium row wraps on small screens:** Many player chips can wrap awkwardly; a compact stack or horizontal scroll could be considered.
- **Fixed max-w-4xl:** On very wide screens the content stays narrow; optional max-width or reading-width for explanation only could improve readability.
- **What-if sliders:** Many parameters create a long form; grouping by theme or collapsible groups could help.

### 4.6 Accessibility and feedback

- **Verification badge:** Scope is in a title attribute; full scope text could be visible on focus or in a small popover.
- **Confidence bar:** No aria or live region when confidence is announced; consider aria-valuenow/valuetext for the bar.
- **Refine success:** Only failure shows a toast; success could show a brief confirmation (e.g. "Analysis updated") to reinforce that something happened.

---

## 5. Animation recommendations (where, which, why)

The page already uses **RevealSection** with **sectionReveal** (opacity + y: 30 → 0, 0.5s easeOut) on scroll via `useInView`. Below are targeted additions and where to use them.

### 5.1 Page load (initial paint)

| Stage | Animation | Where | Why |
|-------|-----------|--------|-----|
| **Container enter** | `fadeIn` or very short `slideUp` (e.g. 0.3s) | The main `Container` wrapping all sections | Avoids a flat pop; gives a single "page arrived" cue. |
| **Recommendation card** | `scale` (0.98 → 1) or `slideUp` with delay 0.1s | `RecommendationCard` | Hero feels like the main result; slight scale or slide draws focus without being loud. |
| **Game type badge** | Same as card or part of a **stagger** | Wrapper around GameTypeBadge + RecommendationCard | Badge and card feel like one unit; stagger (0.05–0.1s delay) between badge and card is enough. |

**Suggested implementation:** Wrap the first `RevealSection` (Recommendation block) in a parent that uses `initial="hidden"` and `animate="visible"` with a short delay (e.g. 0.15s) so it does not compete with the existing scroll reveal. Use `slideUp` or `scale` for that block only on first load; keep scroll-triggered reveal for when the user scrolls back up.

### 5.2 Scroll-triggered section reveal (current + refinements)

| Stage | Animation | Where | Why |
|-------|-----------|--------|-----|
| **Keep sectionReveal** | opacity 0→1, y 30→0, 0.5s easeOut | All four sections + warnings | Already good; reinforces "one section at a time" as user scrolls. |
| **Stagger children inside sections** | `stagger` (delayChildren 0.08, staggerChildren 0.06) | Inside Section 2 (heading + VisualizationTabs) and Section 3 (heading + ExplanationPanel) | Heading appears first, then content; reduces a single big block appearing at once. |
| **Explanation panel sections** | Optional: first section visible, rest fade in with 0.05s stagger | The list of six sections + Assumptions | Long list benefits from a soft sequential reveal when the Explanation block enters view. |

**Suggested implementation:** Add a `variants` + `staggerChildren` wrapper only around the content (not the section heading) for Visualizations and Explanation, so the heading is already part of the section reveal and the inner content staggers slightly after.

### 5.3 Interactive feedback

| Stage | Animation | Where | Why |
|-------|-----------|--------|-----|
| **Cards hover** | `hoverLift` (y: -4, spring) | GlassCards (Recommendation, Explanation, Warning card) | Affordance that blocks are distinct; consistent with design system. |
| **Explanation section headers** | `whileTap: { scale: 0.98 }` | Collapsible section buttons | Click feels responsive. |
| **Refine button** | `whileHover` slight scale or glow, `whileTap` scale 0.97 | "Refine analysis" (or equivalent) in AssumptionSliders | Clear CTA feedback. |
| **Export menu trigger** | Same as Refine | InlineExportMenu button | Consistency across primary actions. |

**Suggested implementation:** Apply `hoverLift` from `animations.ts` to `GlassCard` wrappers; add `whileTap` to the explanation section buttons and to Refine/Export buttons.

### 5.4 Data updates (refine, cache load)

| Stage | Animation | Where | Why |
|-------|-----------|--------|-----|
| **After refine** | Short highlight on changed areas | RecommendationCard (strategy/outcome), Equilibrium row, Payoff delta block in What-if | User sees what changed without re-reading the whole page. |
| **Highlight variant** | e.g. 1.5s background flash (primary/10 or amber/10) then transition to transparent | Wrapper divs around recommendation text and payoff deltas | Draws attention to updated values; fades so it does not stay distracting. |
| **Skeleton → data** | `AnimatePresence` + `fadeIn`/`slideUp` on first data render | When loading becomes success, replace skeletons with real sections | Avoids hard cut; gives a clear "content ready" moment. |

**Suggested implementation:** When `data` switches from null to a result, wrap the main content in `AnimatePresence` and use `pageTransition` or a 0.3s fade for the first paint of sections. For refine: when `previousEquilibrium !== currentEquilibrium`, add a temporary class or Framer Motion `animate` (e.g. backgroundColor) on the Recommendation card and the "Impact of parameter changes" block, then transition back to normal after ~1.5s.

### 5.5 Micro-motion and polish

| Stage | Animation | Where | Why |
|-------|-----------|--------|-----|
| **Confidence bar fill** | Animate `width` from 0 to `confidencePct` over 0.6–0.8s after mount | RecommendationCard confidence bar | Bar feels "computed" rather than static. |
| **Verification badge** | Optional: very short `scale` (0.95 → 1) when visible | VerificationBadge | Small reward for "verified" state. |
| **Number badges (1–4)** | Optional: `scale` 0.9 → 1 with 0.2s delay per section when section enters view | Section headings | Reinforces section order; keep subtle. |

**Suggested implementation:** In RecommendationCard, give the confidence bar div a Framer Motion `initial={{ width: 0 }}` and `animate={{ width: `${confidencePct}%` }}` with `transition: { duration: 0.7, ease: "easeOut" }`. For verification badge and number badges, use the same idea with `scale` and a short delay if you want extra polish.

### 5.6 Summary table

| Area | Animation | When | Purpose |
|------|-----------|------|---------|
| Page load | fadeIn/slideUp on container; scale or slideUp on Recommendation block | First paint | Soft entry; hero emphasis. |
| Scroll | sectionReveal (keep); optional stagger inside Section 2 & 3 | useInView | Section-by-section reveal; less blocky. |
| Hover/tap | hoverLift on cards; whileTap on buttons/accordions | User interaction | Affordance and feedback. |
| Refine | Short highlight on recommendation + payoff deltas | After refine completes | Show what changed. |
| Skeleton → content | AnimatePresence + short fade/slide | Loading → success | Smoother handoff. |
| Confidence bar | Width 0 → value | Mount | Bar feels dynamic. |

Implementing these in order of impact: (1) skeleton → content transition, (2) confidence bar fill, (3) hoverLift on cards and tap feedback on buttons, (4) post-refine highlight, (5) optional stagger inside sections and micro-motion on badges — will make the results page feel more coherent and responsive without overwhelming the user.
