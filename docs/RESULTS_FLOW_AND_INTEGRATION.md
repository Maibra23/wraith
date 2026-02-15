# How results are presented and frontend-backend integration

## How results are presented

End-to-end flow:

1. User submits a scenario (frontend POST /analyze/ with { scenario }).
2. Backend runs the pipeline: parse scenario, classify game type, solve (equilibrium or bargaining), verify, then generate explanation and assumptions via LLM.
3. Backend stores the internal AnalysisResult in the session store and returns a formatted AnalysisResponse (JSON).
4. Frontend receives that JSON, optionally caches it by analysis_id in sessionStorage, and navigates to the results page (e.g. /results/[sessionId]).
5. Results page loads data either from cache or GET /analyze/{session_id}, then maps the response into React state and renders four main sections in order:

   Section 1 – Recommendation  
   - Uses: classification (game type, confidence, reasoning), solution (recommended_strategy, expected_outcome, equilibrium), metadata (verification_passed, verification_status, verification_scope).  
   - Rendered by: GameTypeBadge + RecommendationCard.

   Section 2 – Visualizations  
   - Uses: visualization (array of { type, title, description, data }), solution.equilibrium.  
   - Rendered by: VisualizationTabs.

   Section 3 – Explanation  
   - Uses: explanation (summary, action, opponent_perspective, outcome, insights, caveats, assumptions).  
   - Rendered by: ExplanationPanel with six collapsible parts (Situation Summary, Recommended Action, Opponent's Perspective, Expected Outcome, Key Insights, Important Caveats) plus an Assumptions list.  
   - Empty explanation sections still show as placeholders so the layout is always “6 parts + Assumptions”.

   Section 4 – What-if Explorer  
   - Uses: interactive_params (slider params), solution.equilibrium; refine uses POST /analyze/{session_id}/refine.  
   - Rendered by: AssumptionSliders.

   Warnings (if any) come from response.warnings and are shown in a separate card.

So yes: that is how results are intended to be presented. The order and which fields drive which section are fixed and aligned between backend and frontend.

## Frontend–backend contract

Backend (AnalysisResponse in backend/src/models/responses.py):

- analysis_id: str  
- classification: { primary_classification, confidence, reasoning }  
- solution: { recommended_strategy, expected_outcome, success_probability, equilibrium: { strategies, payoffs, type } }  
- explanation: { summary, action, opponent_perspective, outcome, insights, caveats, assumptions: string[] }  
- interactive_params: Record of InteractiveParam (current, min, max, step, label)  
- visualization: list of { type, title?, description?, data }  
- metadata: { processing_time_ms, model_used, verification_passed, verification_status?, verification_scope?, verification_was_checked? }  
- warnings: string[]

Frontend (types/analysis.ts and usage in results-page-content.tsx):

- AnalysisResult mirrors AnalysisResponse (analysis_id, classification, solution, explanation, interactive_params, visualization, metadata, warnings).  
- ExplanationResult has the same six text fields plus assumptions array; results-page-content passes them 1:1 into ExplanationPanel.  
- Defaults are applied only when a field is missing (e.g. empty explanation object, empty visualization array) so the UI does not assume extra fields.

Integration points:

- POST /analyze/ and GET /analyze/{session_id} return the same AnalysisResponse shape. Refine returns the same shape.  
- The backend builds explanation from (a) one LLM markdown string parsed by _parse_explanation_sections into summary/action/opponent_perspective/outcome/insights/caveats, and (b) assumptions from surfaced critical_assumptions (with optional impact/if_wrong appended).  
- Frontend does not rename or re-key explanation fields; it passes them straight into ExplanationPanel. So the integration is aligned.

## Summary

Results are presented in four main sections (Recommendation, Visualizations, Explanation, What-if Explorer) plus warnings. The explanation is designed as six parts plus Assumptions and is wired from backend Explanation model to ExplanationPanel with the same field names. Frontend and backend are integrated around a single response shape (AnalysisResponse / AnalysisResult); no extra mapping is applied to explanation beyond defaults for missing data.
