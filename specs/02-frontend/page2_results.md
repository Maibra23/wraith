# Page 2: Results Specification

<!-- Specification for analysis results page -->

**Route:** `/results/[sessionId]` (frontend `src/app/results/[sessionId]/page.tsx`)

**Purpose:** Display analysis result: recommendation, game type, explanation, visualizations, and refinement sliders.

**Key behavior:**
- Load analysis via `GET /analyze/{sessionId}` or from sessionStorage cache (after redirect from analyze).
- Recommendation card (main strategy), game type badge with confidence.
- Explanation panel (summary, action, opponent perspective, outcome, insights, caveats, assumptions).
- Visualization tabs: matrix, bar, game tree, Pareto, timeline, simplex, Shapley (by game type); see backend/src/api/visualization_builder.py.
- Assumption sliders for interactive params; "Re-analyze" calls `POST /analyze/{sessionId}/refine` with `param_adjustments`.
- Export menu (PDF, JSON, Markdown). Warnings banner when present; dismissible.

**Components:** ResultsPageContent, RecommendationCard, GameTypeBadge, ExplanationPanel, VisualizationTabs, AssumptionSliders, InlineExportMenu. See `frontend/src/components/results/` and `frontend.md`.
