# Scenario Analysis Comprehensive Review - Changelog

**Date:** 2026-02-22
**Scope:** Full analysis of 23 example scenarios across 8 game-theory categories

---

## Summary

This document details all corrections and improvements made following a comprehensive review of the example scenarios, classification pipeline, visualization components, and solvers.

---

## 1. Example Scenario Fixes

### File: `frontend/src/lib/scenario-examples.ts`

#### 1.1 `friends-move` (Classic 2x2 - Prisoner's Dilemma)

**Issue:** Payoff ordering did not follow standard PD structure (T > R > P > S).
- Original: Skipper got +$200 (same as mutual cooperation), making defection not clearly dominant
- The "Both Skip" outcome was -$500, worse than the sucker payoff

**Fix:** Corrected payoffs to follow proper PD ordering:
- **T (Temptation):** +$300 (skip when other helps)
- **R (Reward):** +$200 (both help)
- **P (Punishment):** -$50 (both skip - manageable but costly)
- **S (Sucker):** -$100 (help when other skips - worst outcome)

**Why:** Ensures the scenario correctly demonstrates the PD dilemma where defection dominates despite mutual cooperation being better for both.

---

#### 1.2 `roommate-couch` (Bargaining)

**Issue:** BATNA semantics were confusing. "Jamie'd pay $100 to repair" is a cost, not a BATNA value.

**Fix:** Clarified by adding:
- Explicit value statements: "worth $400 in comfort value to me and $350 to Jamie"
- Clear BATNA values: "My BATNA = $0, Jamie's BATNA = $50 (value after repairs)"
- Surplus calculation: "$150 surplus to split"

**Why:** BATNA must represent the value of the outside option, not the cost to achieve it. This prevents misinterpretation in bargaining calculations.

---

#### 1.3 `couple-gift-card` (Bargaining)

**Issue:** Missing explicit BATNA - unclear what happens if they can't agree.

**Fix:** Added "If they can't agree, the card expires worthless (BATNA = $0 each)"

**Why:** Nash bargaining requires a disagreement point. Without explicit BATNA, the solver may produce incorrect splits.

---

#### 1.4 `salary-negotiation` (Bargaining)

**Issue:** TechVenture's BATNA description was confusing ("roughly $0 if they lose me, re-hire cost $15,000").

**Fix:** Restructured to:
- "TechVenture values filling this role at $110,000 (productivity gains)"
- "Their BATNA is hiring someone else for $95,000, giving them net value of $15,000"
- "The surplus to split is $110,000 - $80,000 = $30,000"

**Why:** Clarifies that BATNA is the value of the alternative, and explicitly shows the surplus available for negotiation.

---

#### 1.5 `three-friends-subscription` (Cooperative)

**Issue:** Original framing conflated costs with values. "Maya would pay $10" is ambiguous - is that a cost or a value?

**Fix:** Reframed with explicit coalition values:
- "v(Maya) = $20, v(James) = $15, v(Sam) = $10"
- "v(Maya,James) = $35, v(Maya,Sam) = $30, v(James,Sam) = $25"
- "v(all three) = $45; cost = $40; surplus = $5"

**Why:** Shapley value computation requires characteristic function values v(S), not individual costs.

---

#### 1.6 `classmates-cost-share` (Cooperative)

**Issue:** Same cost-vs-value confusion as subscription scenario.

**Fix:** Added explicit coalition values and surplus calculation:
- Individual values: Priya $35, Marcus $30, Jordan $25
- Coalition values for all subsets
- "Grand coalition surplus = $90 - $50 = $40"

**Why:** Ensures the solver can correctly compute Shapley values from coalition value data.

---

## 2. Classification Rule Improvements

### File: `backend/src/game_theory/rules.py`

#### 2.1 Added Payoff Structure Analysis for PD vs Stag Hunt

**New Function:** `_analyze_payoff_structure(context)`

**Purpose:** Distinguishes PD (T > R) from Stag Hunt (R > T) by analyzing actual payoff values in the context.

**Change:** `rule_prisoners_dilemma_pattern` now:
- Checks for Stag Hunt indicators before classifying as PD
- Uses payoff structure analysis when available
- Defers to coordination rule when payoff structure suggests Stag Hunt

**Why:** Many scenarios have similar language (cooperation/defection) but different payoff structures. Payoff analysis provides more accurate classification.

---

#### 2.2 Enhanced Stag Hunt Detection in Coordination Rule

**Changes to `rule_coordination_pattern`:**
- Expanded stag hunt indicators: "trust", "risk", "uncertain", "both benefit most", "payoff-dominant", "risk-dominant"
- Integrated payoff structure analysis
- Higher confidence (0.92) when payoff structure confirms classification

**Why:** Stag Hunt is often misclassified as PD due to similar language. Better detection prevents this confusion.

---

#### 2.3 Improved Bargaining vs Sequential Detection

**Changes to `rule_bargaining_with_batna`:**
- Now distinguishes between Nash Bargaining (simultaneous) and Alternating Offers (sequential)
- Added sequential negotiation indicators: "take turns", "counter offer", "rounds of", "rubinstein"
- Routes to `ALTERNATING_OFFERS` when both BATNA exists and sequential indicators are present

**Why:** Sequential bargaining (Rubinstein model) has different equilibrium predictions than simultaneous Nash bargaining.

---

#### 2.4 Enhanced Coalition/Cost-Sharing Pattern Detection

**Changes to `rule_coalition_pattern`:**
- Added subscription/service sharing patterns: "family plan", "shared plan", "streaming"
- Added coalition value notation patterns: "v(", "grand coalition", "surplus"
- Single coalition keyword + "Shapley" now triggers classification (vs requiring 2 keywords)
- Expanded cost sharing patterns: "split the $", "sharing the cost"

**Why:** Cooperative game scenarios use varied terminology. Better pattern matching improves classification accuracy.

---

## 3. Visualization Enhancements

### File: `frontend/src/components/visualization/payoff-matrix.tsx`

#### 3.1 Improved Multi-Player Slice Explanation

**Issue:** When showing 2-player slices of 3+ player games, users may not understand why other players are "fixed."

**Fix:** Enhanced the multi-player context note:
- Added header: "Multi-player game: Showing 2-player slice"
- Clearer explanation of what "fixed position" means
- Added footnote: "The full game has N players. Results may differ under other fixed strategies."
- Visual distinction with amber color scheme

**Why:** Users unfamiliar with game theory need context about dimensionality reduction in visualizations.

---

### File: `backend/src/api/visualization_builder.py`

#### 3.2 Enhanced Timeline Generation for Repeated Games

**New Function:** `_extract_stage_game_payoffs(context, equilibrium_strategies)`

**Purpose:** Extracts per-round payoffs from stage game when equilibrium payoffs are unavailable.

**Changes to `_build_timeline_viz`:**
- First tries equilibrium payoffs from solver
- Falls back to extracting stage game payoffs based on equilibrium strategies
- Looks for payoffs matching "both cooperate", "mutual", etc.

**Why:** Timeline visualization was showing flat lines when solver didn't return per-round payoffs. Now extracts from context.

---

## 4. Solver Robustness Improvements

### File: `backend/src/solvers/bargaining.py`

#### 4.1 BATNA Value/Cost Confusion Warning

**Issue:** Users sometimes input costs as BATNA values (e.g., "$100 to repair" as BATNA = 100 instead of BATNA = 0 or negative).

**Fix:** Added warnings in `solve()` method:
- Warning when BATNAs are negative (might be intentional but unusual)
- Warning when scenario mentions "repair", "pay", or "cost" near BATNA - suggests possible confusion
- Explains: "BATNA should be the value of the outside option to the player"

**Why:** Prevents silent incorrect calculations from misinterpreted BATNA semantics.

---

### File: `backend/src/solvers/cooperative.py`

#### 4.2 Enhanced Coalition Value Parsing

**Changes to `CharacteristicFunction.from_context`:**
- Now supports player labels (e.g., "Maya") in addition to IDs
- Handles multiple coalition notation formats:
  - Comma-separated: "Maya,James"
  - Plus-separated: "Maya+James"
  - Natural language: "Maya and James"
  - Function notation: "v(Maya,James)"
- Case-insensitive label matching

**Why:** LLM parsers may use player labels instead of IDs in payoff outcomes. Flexible parsing improves robustness.

---

### File: `backend/src/solvers/auction.py`

#### 4.3 Risk Neutrality and Distribution Assumptions Warnings

**Added warnings for auction results:**

1. **First-price and All-pay auctions:**
   - "Assumes risk-neutral bidders. Risk-averse bidders typically bid higher."

2. **First-price auctions:**
   - "Formula b*(v) = v×(n-1)/n assumes uniform value distribution."

3. **Common-value auctions:**
   - "Winner's curse analysis assumes rational bidders aware of selection bias."

**Why:** Auction equilibrium formulas depend on assumptions that may not hold in real scenarios. Explicit warnings help users interpret results correctly.

---

## 5. Pattern Prevention for Future Issues

### Classification Rules (backend/src/game_theory/rules.py)

The enhanced classification rules now:
1. **Validate payoff structure** before classifying PD vs Stag Hunt
2. **Check for conflicting indicators** (e.g., trust language in PD scenarios)
3. **Use multi-signal confirmation** (keywords + structure + timing)

### Solver Warnings (various solver files)

Solvers now emit warnings for:
1. **Ambiguous inputs** (negative BATNAs, cost-as-value confusion)
2. **Hidden assumptions** (risk neutrality, distribution assumptions)
3. **Missing data** (empty coalition values, missing valuations)

### Visualization Fallbacks (backend/src/api/visualization_builder.py)

Visualization builder now:
1. **Tries multiple data sources** for timeline payoffs
2. **Provides clear empty states** when data is insufficient
3. **Explains dimensionality reduction** for multi-player games

---

## Files Modified

| File | Changes |
|------|---------|
| `frontend/src/lib/scenario-examples.ts` | Fixed 6 example scenarios |
| `frontend/src/components/visualization/payoff-matrix.tsx` | Improved multi-player slice UX |
| `backend/src/game_theory/rules.py` | Added payoff analysis, improved 4 rules |
| `backend/src/api/visualization_builder.py` | Enhanced timeline generation |
| `backend/src/solvers/bargaining.py` | Added BATNA confusion warnings |
| `backend/src/solvers/cooperative.py` | Enhanced coalition parsing |
| `backend/src/solvers/auction.py` | Added assumption warnings |

---

## Testing Recommendations

1. **Scenario Classification:** Run all 23 examples through classification to verify correct game types
2. **Payoff Matrix:** Test 3+ player games to verify slice explanation renders correctly
3. **Timeline:** Test repeated game scenarios to verify non-flat timeline generation
4. **Bargaining:** Test with various BATNA formats to verify warning generation
5. **Cooperative:** Test with player labels vs IDs in coalition descriptions
6. **Auctions:** Verify warnings appear in explanation output

---

## Future Considerations

1. **Automated Payoff Validation:** Add pre-solve validation to check payoff ordering consistency
2. **Interactive BATNA Clarification:** Prompt user when BATNA interpretation is ambiguous
3. **Coalition Value Inference:** When explicit v(S) not provided, infer from individual values
4. **Scenario Templates:** Add inline validation hints in example scenarios
