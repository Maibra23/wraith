---
name: ""
overview: ""
todos: []
isProject: false
---

# E2E LLM Diagnostic Evaluation - Phase 2 Action Plan

## Current Status: Post-Harness Fix Baseline Established

**Date:** 2026-03-03

**Last Run:** 24 scenarios attempted, 16 completed, 8 HTTP 500 errors

---

## 1. Baseline Metrics (After Harness Fix)

| Component | Before Fix | After Fix | Target | Gap |

|-----------|------------|-----------|--------|-----|

| context_understanding | 0% | **72.2%** | >80% | 7.8% |

| payoff_extraction | 0% | **30.3%** | >70% | 39.7% |

| solution_quality | 31.0% | 31.9% | >70% | 38.1% |

| classification | 100% | 100% | 100% | ✓ |

| input_parsing | 84.6% | 85.0% | >90% | 5% |

| explanation_clarity | 88.1% | 89.9% | >90% | 0.1% |

| **Average Score** | 51.2 | **68.4** | >80% | 11.6% |

**Harness Fix Verified:** context_understanding and payoff_extraction now receive actual data.

---

## 2. Critical Issues Identified

### P0: HTTP 500 Crashes (8 scenarios)

These game types cause backend crashes:

| Scenario | Game Type | Category |

|----------|-----------|----------|

| bargaining_divide_dollar | divide_dollar | Bargaining |

| repeated_tit_for_tat | tit_for_tat | Repeated |

| multiplayer_public_goods | public_goods | Multiplayer |

| multiplayer_volunteer | volunteer_dilemma | Multiplayer |

| multiplayer_tragedy | tragedy_of_commons | Multiplayer |

| auction_first_price | first_price_auction | Auction |

| auction_second_price | second_price_auction | Auction |

| auction_all_pay | all_pay_auction | Auction |

**Root Cause Hypothesis:** Missing or incomplete solver/classifier implementations for these game types.

### P1: Solution Quality = 0% (5 game types)

| Scenario | Game Type | Solution Score | Likely Cause |

|----------|-----------|----------------|--------------|

| bargaining_nash | nash_bargaining | 0% | BATNAs still not inferred correctly |

| sequential_stackelberg | stackelberg | 0% | ExtensiveFormSolver missing actions |

| cooperative_cost_share | cost_sharing_game | 0% | CooperativeSolver needs coalition payoffs |

| cooperative_voting | voting_game | 0% | Voting solver not implemented |

| cooperative_coalition | coalition_game | 0% | Coalition value extraction failing |

### P2: Payoff Extraction = 0% (7 game types)

| Scenario | Game Type | Payoff Score | Reason |

|----------|-----------|--------------|--------|

| sequential_entry | entry_deterrence | 0% | No matrix, sequential structure |

| sequential_stackelberg | stackelberg | 0% | Quantity competition, no explicit payoffs |

| signaling_job_market | job_market_signaling | 0% | Type-dependent payoffs |

| signaling_cheap_talk | cheap_talk | 0% | Communication game structure |

| cooperative_cost_share | cost_sharing_game | 0% | Coalition format expected |

| cooperative_voting | voting_game | 0% | Voting weights, not payoffs |

| cooperative_coalition | coalition_game | 0% | Coalition values expected |

---

## 3. Improvement Phases

### Phase 1: Fix HTTP 500 Crashes (P0)

**Goal:** All 24 scenarios complete without crashes.

#### Step 1.1: Investigate crash logs

```bash
# Run with verbose logging
python run_backend.py --log-level DEBUG

# In another terminal, trigger one failing scenario
curl -X POST http://localhost:8000/analyze/ \
  -H "Content-Type: application/json" \
  -d '{"scenario": "Two people want to split $100. They each simultaneously write down how much they want."}'
```

#### Step 1.2: Identify missing handlers

Check these files for each failing type:

- `backend/src/game_theory/classifier/rules.py` - Does rule exist?
- `backend/src/solvers/` - Does solver exist for this type?
- `backend/src/core/pipeline.py` - Is type routed correctly?

#### Step 1.3: Implement minimal fallback handlers

For each missing type, implement at minimum:

```python
# Example: divide_dollar fallback
class DivideDollarSolver(BaseSolver):
    def solve(self, context: GameContext) -> SolverResult:
        # Even split as default
        players = context.players or ["Player 1", "Player 2"]
        total = context.total_value or 100
        return SolverResult(
            equilibrium=Equilibrium(
                strategies={p: f"Claim ${total/len(players):.0f}" for p in players},
                payoffs={p: total/len(players) for p in players},
                type="nash"
            ),
            recommended_strategy=f"Claim half (${total/2:.0f})",
            expected_outcome=f"Equal split if both rational"
        )
```

#### Step 1.4: Verification

```bash
python -m tests.e2e_diagnostic.run --all --no-stress
# Expect: 24/24 scenarios complete (no HTTP 500)
```

---

### Phase 2: Fix Solution Quality (P1)

**Goal:** solution_quality > 50% for all game types.

#### Step 2.1: Nash Bargaining Fix

**Current issue:** BATNA inference added but solution still 0%.

**Investigation:**

```python
# Add to bargaining solver debug
print(f"BATNAs: {outside_options}")
print(f"Surplus: {surplus}")
print(f"Nash solution: {solution}")
```

**Likely fix:** Ensure inferred BATNAs are actually used in Nash product calculation.

#### Step 2.2: Stackelberg/Entry Fix

**Current issue:** ExtensiveFormSolver needs `context.actions` populated.

**Fix approach:**

1. Parser must extract leader/follower actions from scenario text
2. Or: Infer standard actions (e.g., quantity levels, entry/stay out)

```python
# In prompt_parser.py, add action inference
if game_type in ["stackelberg", "entry_deterrence"]:
    context.actions = infer_sequential_actions(scenario_text, context.players)
```

#### Step 2.3: Cooperative Games Fix

**Current issue:** CooperativeSolver expects coalition_values, not matrix payoffs.

**Options:**

1. **Parser fix:** Extract coalition values from scenario
2. **Solver fix:** Infer coalition values from individual descriptions
3. **Fallback:** Use equal division (Shapley approximation)

**Minimal fix:**

```python
# In CooperativeSolver
if not context.coalition_values:
    # Infer from context
    n = len(context.players)
    total = context.total_value or 100
    context.coalition_values = {
        frozenset(context.players): total,
        **{frozenset([p]): total/n for p in context.players}
    }
```

#### Step 2.4: Verification

```bash
python -m tests.e2e_diagnostic.run --scenario bargaining_nash
python -m tests.e2e_diagnostic.run --scenario sequential_stackelberg
python -m tests.e2e_diagnostic.run --scenario cooperative_cost_share
# Expect: solution_quality > 50% for each
```

---

### Phase 3: Improve Payoff Extraction (P2)

**Goal:** payoff_extraction > 60% average.

#### Step 3.1: Non-matrix game payoff handling

The harness extracts payoffs from `solution.equilibrium.payoffs` and `visualization[matrix].data`. For non-matrix games, this fails.

**Fix:** Extend harness to also check:

- `solution.equilibrium.payoffs` (already done)
- `context` within explanation text (parse numbers)
- `metadata.computed_values` (if added to API)

#### Step 3.2: Update payoff audit prompt

Current prompt expects matrix-style payoffs. Update to handle:

- Coalition values
- Continuous values (bid amounts, quantities)
- Type-conditional payoffs (signaling)

```python
# In prompts.py, update PAYOFF_AUDIT_PROMPT
"""
For non-matrix games, payoffs may be:
- Coalition values (cooperative games): {coalition: value}
- Bid strategies (auctions): optimal bid as function of valuation
- Quantities (Stackelberg): output levels per player
- Signals (signaling games): type-dependent strategies

Score based on whether the relevant payoff structure is captured.
"""
```

#### Step 3.3: Verification

```bash
python -m tests.e2e_diagnostic.run --all --no-stress
# Expect: payoff_extraction > 50%
```

---

### Phase 4: Minor Improvements (P3)

#### Step 4.1: Input parsing - timing signals

**Current:** 85% (missing timing signals flagged in most scenarios)

**Fix:** Add timing inference to parser:

```python
TIMING_KEYWORDS = {
    "simultaneous": ["simultaneously", "at the same time", "without knowing"],
    "sequential": ["then", "after", "observes", "responds", "in response"],
    "repeated": ["each round", "repeatedly", "over time", "n times"]
}
```

#### Step 4.2: Explanation clarity - minor refinements

**Current:** 89.9% (already close to target)

**Fix:** Ensure all explanations include:

- Explicit "What to do" section
- Key assumptions listed
- Alternative scenarios mentioned

---

## 4. Implementation Priority & Dependencies

```
┌─────────────────────────────────────────────────────────────┐
│  P0: Fix HTTP 500 Crashes (8 scenarios)                     │
│  ├── 1.1 Investigate crash logs                             │
│  ├── 1.2 Identify missing handlers                          │
│  ├── 1.3 Implement minimal fallbacks                        │
│  └── 1.4 Verify all 24 complete                             │
└─────────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────────┐
│  P1: Fix Solution Quality (5 game types at 0%)              │
│  ├── 2.1 Nash bargaining BATNA fix                          │
│  ├── 2.2 Stackelberg/entry action inference                 │
│  ├── 2.3 Cooperative coalition value inference              │
│  └── 2.4 Verify solution_quality > 50%                      │
└─────────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────────┐
│  P2: Improve Payoff Extraction                              │
│  ├── 3.1 Non-matrix game handling in harness                │
│  ├── 3.2 Update audit prompts                               │
│  └── 3.3 Verify payoff_extraction > 60%                     │
└─────────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────────┐
│  P3: Minor Improvements                                     │
│  ├── 4.1 Timing signal inference                            │
│  └── 4.2 Explanation refinements                            │
└─────────────────────────────────────────────────────────────┘
```

---

## 5. Success Criteria

| Phase | Metric | Target | Current |

|-------|--------|--------|---------|

| P0 | Scenarios completed | 24/24 | 16/24 |

| P0 | HTTP 500 errors | 0 | 8 |

| P1 | solution_quality average | >50% | 31.9% |

| P1 | Games with 0% solution | 0 | 5 |

| P2 | payoff_extraction average | >60% | 30.3% |

| P2 | Games with 0% payoff | 0 | 7 |

| P3 | input_parsing average | >90% | 85% |

| P3 | explanation_clarity | >90% | 89.9% |

| **Final** | **Average Score** | **>80%** | **68.4%** |

---

## 6. Files to Modify

### P0: Crash Fixes

- `backend/src/game_theory/classifier/rules.py` - Add missing rules
- `backend/src/solvers/__init__.py` - Register new solvers
- `backend/src/solvers/auction.py` - Implement auction solvers
- `backend/src/solvers/multiplayer.py` - Implement multiplayer solvers
- `backend/src/core/pipeline.py` - Add routing for new types

### P1: Solution Quality

- `backend/src/solvers/bargaining.py` - Fix BATNA usage
- `backend/src/solvers/extensive_form.py` - Add action inference
- `backend/src/solvers/cooperative.py` - Add coalition value inference
- `backend/src/llm/prompts/parse.py` - Extract game-specific context

### P2: Payoff Extraction

- `tests/e2e_diagnostic/harness.py` - Handle non-matrix payoffs
- `tests/e2e_diagnostic/prompts.py` - Update audit prompts

### P3: Minor

- `backend/src/llm/prompts/parse.py` - Timing inference
- `backend/src/llm/prompts/explain.py` - Structure improvements

---

## 7. Verification Commands

```bash
# After each phase, run:

# Quick smoke test (1 scenario)
python -m tests.e2e_diagnostic.run --scenario classic_pd_move

# Full regression (all scenarios)
python -m tests.e2e_diagnostic.run --all --no-stress

# Check specific failing types
python -m tests.e2e_diagnostic.run --scenario auction_first_price
python -m tests.e2e_diagnostic.run --scenario bargaining_nash
python -m tests.e2e_diagnostic.run --scenario cooperative_cost_share

# Generate comparison report
diff tests/e2e_diagnostic/results/summary_*.txt
```

---

## 8. Risk Assessment

| Risk | Impact | Mitigation |

|------|--------|------------|

| Solver changes break working games | High | Run full regression after each change |

| HTTP 500 root cause deeper than expected | Medium | Start with minimal fallback, refine later |

| Payoff audit prompt changes lower other scores | Medium | Test prompt changes on subset first |

| Parser changes affect classification | High | Classification already 100%, be conservative |

---

## 9. Next Steps

**Immediate (P0):**

1. Check backend logs for the 8 HTTP 500 scenarios
2. Identify which component is failing (classifier? solver? formatter?)
3. Implement minimal handler for each failing type

**Command to start:**

```bash
# Start backend with debug logging
python run_backend.py --log-level DEBUG

# In another terminal, test one failing scenario
python -m tests.e2e_diagnostic.run --scenario auction_first_price
# Watch backend logs for traceback
```

---

## Appendix A: Detailed Results by Scenario

| Scenario | Type | Input | Class | Context | Payoff | Solution | Explain | Overall |

|----------|------|-------|-------|---------|--------|----------|---------|---------|

| classic_pd_move | prisoners_dilemma | 42 | ✓ | 90% | 30% | 70% | 98% | 77.4 |

| classic_coordination | coordination | 45 | ✓ | 85% | 80% | 88% | 98% | 90.3 |

| classic_chicken | chicken | 45 | ✓ | 70% | 30% | 30% | 90% | 68.5 |

| classic_stag_hunt | stag_hunt | 42 | ✓ | 90% | 50% | 82% | 96% | 83.0 |

| bargaining_nash | nash_bargaining | 45 | ✓ | 60% | 30% | **0%** | 83% | 61.8 |

| bargaining_divide_dollar | divide_dollar | - | **500** | - | - | - | - | - |

| bargaining_alternating | alternating_offers | 35 | ✓ | 60% | 95% | 20% | 88% | 75.3 |

| bargaining_ultimatum | ultimatum_game | 45 | ✓ | 75% | 80% | 50% | 83% | 81.6 |

| sequential_trust | trust_game | 42 | ✓ | 70% | 60% | 60% | 92% | 78.3 |

| sequential_entry | entry_deterrence | 42 | ✓ | 75% | **0%** | 30% | 83% | 61.7 |

| sequential_stackelberg | stackelberg | 42 | ✓ | 70% | **0%** | **0%** | 92% | 57.3 |

| repeated_pd | repeated_prisoners_dilemma | 42 | ✓ | 75% | 30% | 30% | 90% | 68.3 |

| repeated_tit_for_tat | tit_for_tat | - | **500** | - | - | - | - | - |

| multiplayer_public_goods | public_goods | - | **500** | - | - | - | - | - |

| multiplayer_volunteer | volunteer_dilemma | - | **500** | - | - | - | - | - |

| multiplayer_tragedy | tragedy_of_commons | - | **500** | - | - | - | - | - |

| signaling_job_market | job_market_signaling | 42 | ✓ | 65% | **0%** | 20% | 92% | 59.6 |

| signaling_cheap_talk | cheap_talk | 42 | ✓ | 70% | **0%** | 30% | 92% | 61.8 |

| auction_first_price | first_price_auction | - | **500** | - | - | - | - | - |

| auction_second_price | second_price_auction | - | **500** | - | - | - | - | - |

| auction_all_pay | all_pay_auction | - | **500** | - | - | - | - | - |

| cooperative_cost_share | cost_sharing_game | 45 | ✓ | 60% | **0%** | **0%** | 97% | 57.2 |

| cooperative_voting | voting_game | 42 | ✓ | 70% | **0%** | **0%** | 83% | 56.4 |

| cooperative_coalition | coalition_game | 42 | ✓ | 70% | **0%** | **0%** | 78% | 55.9 |

**Legend:**

- **500** = HTTP 500 error (backend crash)
- **0%** = Component completely failing
- ✓ = Classification correct

