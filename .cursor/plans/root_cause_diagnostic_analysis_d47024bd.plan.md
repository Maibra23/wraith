---
name: Root Cause Diagnostic Analysis
overview: The 0% scores for context_understanding and payoff_extraction are caused by API response schema mismatch in the evaluation harness. However, 0% solution_quality for 6 cooperative/bargaining game types indicates REAL solver bugs beyond the harness issue.
todos:
  - id: capture-sample-response
    content: Add debug logging to capture full API response structure before any fixes
    status: completed
  - id: verify-visualization-data
    content: Check if visualization[type=matrix].data contains usable payoff information
    status: completed
  - id: fix-harness-context
    content: Modify _run_context_audit to extract context from classification + solution + visualization
    status: completed
  - id: fix-harness-payoff
    content: Modify _run_payoff_audit to extract payoffs from solution.equilibrium.payoffs OR visualization matrix
    status: completed
  - id: rerun-evaluation
    content: Re-run all 16 scenarios after harness fix to get accurate baseline scores
    status: completed
  - id: investigate-solver-failures
    content: Analyze why 6 game types (nash_bargaining, stackelberg, cost_sharing, voting, coalition, repeated_pd) have 0% solution quality
    status: completed
  - id: fix-solver-bugs
    content: Fix solver issues for failing game types identified in investigation
    status: completed
  - id: document-findings
    content: Update ALTERNATIVE_EVALUATION_PLAN.md with schema requirements and lessons learned
    status: completed
---

# Root Cause Diagnostic Analysis (Updated)

## Executive Summary

The evaluation results reveal **TWO distinct problems**:

1. **Harness Bug (P0)**: Schema mismatch causes 0% for context_understanding and payoff_extraction regardless of actual LLM performance. The harness expects `system_output.get("context")` and `system_output.get("payoffs")` but these keys don't exist in `AnalysisResponse`.

2. **Solver Bugs (P2)**: 6 of 16 scenarios have 0% or near-0% solution_quality. This is NOT a harness bug - the solution field EXISTS and is evaluated. These game types have real solver failures:

   - nash_bargaining: 0%
   - stackelberg: 0%
   - cost_sharing_game: 0%
   - voting_game: 0%
   - coalition_game: 0%
   - entry_deterrence: 17%

---

## 1. Confirmed Schema Mismatch (Root Cause #1)

### Harness Code (lines 344-345, 396-397)

```python
# _run_context_audit
context = system_output.get("context", {})  # Returns {} - KEY DOESN'T EXIST
extracted_context = json.dumps(context, indent=2)  # Always "{}"

# _run_payoff_audit
payoffs = system_output.get("payoffs", {})  # Returns {} - KEY DOESN'T EXIST
payoff_structure = json.dumps(payoffs, indent=2)  # Always "{}"
```

### AnalysisResponse Schema (actual keys)

```python
class AnalysisResponse(BaseModel):
    analysis_id: str
    classification: Classification       # ✓ EXISTS
    solution: Solution                    # ✓ EXISTS - HAS equilibrium.payoffs!
    explanation: Explanation              # ✓ EXISTS
    interactive_params: Dict[str, InteractiveParam]
    visualization: List[Visualization]    # ✓ EXISTS - MAY have matrix data
    metadata: Metadata
    warnings: List[str]
    # NO "context" field
    # NO "payoffs" field at root level
```

### Available Payoff Sources (overlooked by original plan)

**Source 1: solution.equilibrium.payoffs**

```python
class Equilibrium(BaseModel):
    strategies: Dict[str, str]  # Player -> action
    payoffs: Dict[str, float]   # Player -> payoff value  <-- USE THIS!
    type: str
```

**Source 2: visualization[type="matrix"].data**

```python
class Visualization(BaseModel):
    type: VisualizationType  # "matrix", "bar", "game_tree", etc.
    data: Dict[str, Any]     # Contains rows, cols, cells for matrix type
```

---

## 2. Solution Quality Analysis (Root Cause #2)

### Score Distribution by Game Type

| Game Type | Solution Score | Category |

|-----------|---------------|----------|

| coordination | 88% | ✓ Working |

| stag_hunt | 82% | ✓ Working |

| prisoners_dilemma | 70% | ✓ Working |

| trust_game | 60% | ⚠ Partial |

| ultimatum_game | 50% | ⚠ Partial |

| chicken | 30% | ⚠ Partial |

| repeated_pd | 30% | ⚠ Partial |

| cheap_talk | 30% | ⚠ Partial |

| alternating_offers | 20% | ✗ Failing |

| signaling_job_market | 20% | ✗ Failing |

| entry_deterrence | 17% | ✗ Failing |

| nash_bargaining | 0% | ✗ Broken |

| stackelberg | 0% | ✗ Broken |

| cost_sharing_game | 0% | ✗ Broken |

| voting_game | 0% | ✗ Broken |

| coalition_game | 0% | ✗ Broken |

### Pattern Analysis

**Working well (50%+):** Classic 2x2 matrix games with pure strategy Nash equilibria

- prisoners_dilemma, coordination, stag_hunt, chicken (partially)

**Failing (0-20%):** Cooperative games, bargaining, sequential games

- All cooperative games: 0%
- All bargaining games: 0-20%
- Sequential games: 0-17%

**Hypothesis:** The solver pipeline handles standard matrix games but lacks proper implementations for:

1. Cooperative game solutions (Shapley value, core, nucleolus)
2. Bargaining solutions (Nash, Kalai-Smorodinsky, Rubinstein)
3. Sequential game solutions (backward induction, SPNE)

---

## 3. Component Score Matrix

| Component | Score | Data Source | Status |

|-----------|-------|-------------|--------|

| classification | 100% | `system_output["classification"]` | ✓ Working |

| input_parsing | 84.6 | Raw scenario text (no API dependency) | ✓ Working |

| explanation_clarity | 88.1 | `system_output["explanation"]` | ✓ Working |

| solution_quality | 31% | `system_output["solution"]` | ⚠ Real bugs |

| context_understanding | 0% | `system_output["context"]` (missing) | ✗ Harness bug |

| payoff_extraction | 0% | `system_output["payoffs"]` (missing) | ✗ Harness bug |

---

## 4. Fix Implementation Plan

### Phase 1: Verify Before Fixing (P0)

**Step 1.1: Capture sample API response**

```python
# Add to harness.py after line 226
import pprint
print("=" * 60)
print("API RESPONSE KEYS:", list(system_output.keys()))
print("SOLUTION KEYS:", list(system_output.get("solution", {}).keys()))
if system_output.get("solution", {}).get("equilibrium"):
    print("EQUILIBRIUM PAYOFFS:", system_output["solution"]["equilibrium"].get("payoffs"))
print("VISUALIZATION COUNT:", len(system_output.get("visualization", [])))
for i, viz in enumerate(system_output.get("visualization", [])):
    print(f"  VIZ[{i}] type={viz.get('type')}, keys={list(viz.get('data', {}).keys())}")
print("=" * 60)
```

**Step 1.2: Run single scenario to verify**

```bash
python -m tests.e2e_diagnostic.harness --scenario classic_pd_move --api-url http://localhost:8000
```

### Phase 2: Fix Harness Schema Mapping (P1)

**Step 2.1: Fix _run_context_audit (lines 338-388)**

```python
async def _run_context_audit(
    self,
    scenario_text: str,
    system_output: dict,
) -> ContextAudit:
    """Run context understanding audit."""
    # FIXED: Extract context from available fields instead of missing "context" key
    classification = system_output.get("classification", {})
    solution = system_output.get("solution", {})
    visualizations = system_output.get("visualization", [])

    # Build context from available data
    matrix_viz = next((v for v in visualizations if v.get("type") == "matrix"), None)

    context_data = {
        "game_type": classification.get("primary_classification", "unknown"),
        "confidence": classification.get("confidence", 0),
        "reasoning": classification.get("reasoning", ""),
        "strategies": solution.get("equilibrium", {}).get("strategies", {}),
        "payoff_matrix": matrix_viz.get("data", {}) if matrix_viz else {},
    }
    extracted_context = json.dumps(context_data, indent=2)

    # ... rest of method unchanged ...
```

**Step 2.2: Fix _run_payoff_audit (lines 390-438)**

```python
async def _run_payoff_audit(
    self,
    scenario_text: str,
    system_output: dict,
) -> PayoffAudit:
    """Run payoff/incentive audit."""
    # FIXED: Extract payoffs from equilibrium or visualization
    solution = system_output.get("solution", {})
    equilibrium = solution.get("equilibrium", {})
    visualizations = system_output.get("visualization", [])

    # Primary source: equilibrium.payoffs
    payoffs = equilibrium.get("payoffs", {})

    # Fallback source: matrix visualization
    if not payoffs:
        matrix_viz = next((v for v in visualizations if v.get("type") == "matrix"), None)
        if matrix_viz:
            payoffs = {"matrix_data": matrix_viz.get("data", {})}

    game_type = system_output.get("classification", {}).get("primary_classification", "unknown")
    payoff_structure = json.dumps(payoffs, indent=2)

    # ... rest of method unchanged ...
```

### Phase 3: Re-evaluate and Analyze (P2)

**Step 3.1: Run full evaluation**

```bash
python -m tests.e2e_diagnostic.harness --all --api-url http://localhost:8000
```

**Step 3.2: Compare before/after scores**

- If context_understanding and payoff_extraction improve → harness fix confirmed
- If solution_quality for cooperative games still 0% → solver bugs confirmed

### Phase 4: Fix Solver Bugs (P3)

After Phase 3 confirms solver issues, investigate:

1. **Cooperative game solvers**: Check if Shapley value, core calculations exist
2. **Bargaining solvers**: Check Nash bargaining, Rubinstein model implementation
3. **Sequential solvers**: Check backward induction, SPNE implementation

Files to investigate:

- `backend/src/solvers/` - solver implementations
- `backend/src/core/` - game type handlers

---

## 5. Verification Checklist

### Harness Fix Verification

- [ ] Run debug logging to confirm API response structure
- [ ] Verify visualization contains matrix data for applicable game types
- [ ] Verify solution.equilibrium.payoffs contains player payoffs
- [ ] Update harness context extraction
- [ ] Update harness payoff extraction
- [ ] Re-run all 16 scenarios
- [ ] Confirm context_understanding > 0%
- [ ] Confirm payoff_extraction > 0%

### Solver Bug Verification

- [ ] Identify which solver is called for each failing game type
- [ ] Check solver logs/errors for 0% solution games
- [ ] Verify solver output structure matches expected format
- [ ] Fix missing/broken solver implementations

---

## 6. Risk Assessment

| Risk | Likelihood | Impact | Mitigation |

|------|------------|--------|------------|

| Visualization doesn't contain matrix data | Medium | Blocks payoff fix | Check solution.equilibrium.payoffs first |

| Solver bugs deeper than expected | High | Delays full fix | Prioritize harness fix to get accurate baseline |

| Re-evaluation produces different results | Low | Confuses comparison | Document before/after clearly |

---

## 7. Dependencies

```
capture-sample-response
        ↓
verify-visualization-data
        ↓
fix-harness-context  ←→  fix-harness-payoff
        ↓
rerun-evaluation
        ↓
investigate-solver-failures
        ↓
fix-solver-bugs
        ↓
document-findings
```

---

## 8. Success Criteria

**Phase 1-2 Success (Harness Fix):**

- context_understanding > 50% (was 0%)
- payoff_extraction > 50% (was 0%)

**Phase 3-4 Success (Solver Fix):**

- solution_quality average > 60% (was 31%)
- All game types > 30% solution quality
- Cooperative games > 50% solution quality