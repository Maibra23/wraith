# Visualization Coverage Analysis

**Generated:** 2026-02-10
**Purpose:** Verify visualization implementation for all 35 game types

## System Architecture

### Backend Pipeline
1. **Analyzer** ([analyzer.py:105](backend/src/core/analyzer.py#L105)) calls `build_visualizations()` after solving
2. **Visualization Builder** ([visualization_builder.py:493](backend/src/api/visualization_builder.py#L493)) routes by game type
3. **API Response** ([analyze.py:105](backend/src/api/routes/analyze.py#L105)) includes `visualization: List[Visualization]`

### Frontend Rendering
- **VisualizationTabs** ([visualization-tabs.tsx:194](frontend/src/components/visualization/visualization-tabs.tsx#L194)) routes to component by type
- **7 Visualization Types** supported (see below)

---

## Supported Visualization Types

| Type | Backend Builder | Frontend Component | Description |
|------|----------------|-------------------|-------------|
| `matrix` | `_build_matrix_viz()` | `PayoffMatrix` | NxM payoff grid for simultaneous games |
| `bar` | `_build_bar_viz()` | `LazyPayoffChart` | Bar chart of equilibrium payoffs |
| `game_tree` | `_build_game_tree_viz()` | `GameTree` | Decision tree for sequential games |
| `pareto_frontier` | `_build_pareto_viz()` | `ParetoFrontier` | Bargaining space with frontier |
| `timeline` | `_build_timeline_viz()` | `StrategyTimeline` | Round-by-round for repeated games |
| `strategy_simplex` | `_build_simplex_viz()` | `StrategySimplex` | Mixed strategy probabilities |
| `shapley_breakdown` | `_build_shapley_viz()` | `ShapleyBreakdown` | Value allocation for coalitions |
| `none` | N/A | EmptyState | Fallback when no data |

---

## Game Type Coverage (All 35 Types)

### ✅ Classic 2×2 Games (8 types)
**Category Set:** `_CLASSIC_2X2` ([visualization_builder.py:450](backend/src/api/visualization_builder.py#L450))

| Game Type | Visualizations | Notes |
|-----------|---------------|-------|
| `prisoners_dilemma` | Matrix + Simplex? + Bar | ✅ Full coverage |
| `chicken` | Matrix + Simplex? + Bar | ✅ Full coverage |
| `stag_hunt` | Matrix + Simplex? + Bar | ✅ Full coverage |
| `battle_of_sexes` | Matrix + Simplex? + Bar | ✅ Full coverage |
| `matching_pennies` | Matrix + Simplex? + Bar | ✅ Zero-sum, mixed strategy |
| `deadlock` | Matrix + Simplex? + Bar | ✅ Full coverage |
| `harmony` | Matrix + Simplex? + Bar | ✅ Full coverage |
| `coordination` | Matrix + Simplex? + Bar | ✅ Full coverage |

**Logic:** ([visualization_builder.py:514-521](backend/src/api/visualization_builder.py#L514-L521))
```python
if gt in _CLASSIC_2X2:
    vizs.append(_build_matrix_viz(context, solution))
    simplex = _build_simplex_viz(solution, context)  # Only if mixed strategy
    if simplex:
        vizs.append(simplex)
    bar = _build_bar_viz(solution, context)
    if bar.type != "none":
        vizs.append(bar)
```

---

### ✅ Bargaining Games (5 types)
**Category Set:** `_BARGAINING` ([visualization_builder.py:456](backend/src/api/visualization_builder.py#L456))

| Game Type | Visualizations | Notes |
|-----------|---------------|-------|
| `nash_bargaining` | Pareto Frontier + Bar | ✅ Cooperative bargaining |
| `ultimatum_game` | Pareto + Bar + Tree | ✅ Sequential + frontier |
| `alternating_offers` | Pareto + Bar + Tree | ✅ Rubinstein bargaining |
| `divide_dollar` | Pareto + Bar | ✅ Simultaneous demand game |
| `kalai_smorodinsky` | Pareto + Bar | ✅ Alternative bargaining solution |

**Logic:** ([visualization_builder.py:524-531](backend/src/api/visualization_builder.py#L524-L531))
```python
elif gt in _BARGAINING:
    vizs.append(_build_pareto_viz(context, solution))
    bar = _build_bar_viz(solution, context, "Equilibrium Split")
    if bar.type != "none":
        vizs.append(bar)
    # Sequential bargaining also gets a tree
    if gt in {GameType.ULTIMATUM_GAME, GameType.ALTERNATING_OFFERS}:
        vizs.append(_build_game_tree_viz(context, solution))
```

---

### ✅ Sequential Games (4 types)
**Category Set:** `_SEQUENTIAL` ([visualization_builder.py:462](backend/src/api/visualization_builder.py#L462))

| Game Type | Visualizations | Notes |
|-----------|---------------|-------|
| `stackelberg` | Tree + Matrix (normal form) + Bar | ✅ Leader-follower |
| `centipede` | Tree + Matrix + Bar | ✅ Backward induction game |
| `trust_game` | Tree + Matrix + Bar | ✅ Investment game |
| `entry_deterrence` | Tree + Matrix + Bar | ✅ Incumbent vs entrant |

**Logic:** ([visualization_builder.py:534-539](backend/src/api/visualization_builder.py#L534-L539))
```python
elif gt in _SEQUENTIAL:
    vizs.append(_build_game_tree_viz(context, solution))
    vizs.append(_build_matrix_viz(context, solution, "Normal Form"))
    bar = _build_bar_viz(solution, context)
    if bar.type != "none":
        vizs.append(bar)
```

---

### ✅ Repeated Games (4 types)
**Category Set:** `_REPEATED` ([visualization_builder.py:467](backend/src/api/visualization_builder.py#L467))

| Game Type | Visualizations | Notes |
|-----------|---------------|-------|
| `repeated_prisoners_dilemma` | Timeline + Matrix (stage) + Bar | ✅ Multi-round PD |
| `grim_trigger` | Timeline + Matrix + Bar | ✅ Strategy for repeated PD |
| `tit_for_tat` | Timeline + Matrix + Bar | ✅ Reciprocal strategy |
| `forgiving_tit_for_tat` | Timeline + Matrix + Bar | ✅ Generous TFT |

**Logic:** ([visualization_builder.py:542-547](backend/src/api/visualization_builder.py#L542-L547))
```python
elif gt in _REPEATED:
    vizs.append(_build_timeline_viz(context, solution))
    vizs.append(_build_matrix_viz(context, solution, "Stage Game Matrix"))
    bar = _build_bar_viz(solution, context, "Per-Round Payoffs")
    if bar.type != "none":
        vizs.append(bar)
```

---

### ✅ Multi-Player Games (4 types)
**Category Set:** `_MULTI_PLAYER` ([visualization_builder.py:472](backend/src/api/visualization_builder.py#L472))

| Game Type | Visualizations | Notes |
|-----------|---------------|-------|
| `public_goods` | Matrix + Bar + Simplex? | ✅ Contribution game |
| `tragedy_of_commons` | Matrix + Bar + Simplex? | ✅ Resource depletion |
| `volunteer_dilemma` | Matrix + Bar + Simplex? | ✅ Mixed strategy NE |
| `minority_game` | Matrix + Bar + Simplex? | ✅ Anti-coordination |

**Logic:** ([visualization_builder.py:550-557](backend/src/api/visualization_builder.py#L550-L557))
```python
elif gt in _MULTI_PLAYER:
    vizs.append(_build_matrix_viz(context, solution))
    bar = _build_bar_viz(solution, context)
    if bar.type != "none":
        vizs.append(bar)
    simplex = _build_simplex_viz(solution, context)
    if simplex:
        vizs.append(simplex)
```

**Note:** Matrix supports 3+ players via `extra_players` slicing ([visualization_builder.py:112-122](backend/src/api/visualization_builder.py#L112-L122))

---

### ✅ Signaling Games (3 types)
**Category Set:** `_SIGNALING` ([visualization_builder.py:477](backend/src/api/visualization_builder.py#L477))

| Game Type | Visualizations | Notes |
|-----------|---------------|-------|
| `beer_quiche` | Tree + Bar | ✅ Sender-receiver game |
| `job_market_signaling` | Tree + Bar | ✅ Separating/pooling equilibria |
| `cheap_talk` | Tree + Bar | ✅ Costless communication |

**Logic:** ([visualization_builder.py:560-564](backend/src/api/visualization_builder.py#L560-L564))
```python
elif gt in _SIGNALING:
    vizs.append(_build_game_tree_viz(context, solution))
    bar = _build_bar_viz(solution, context)
    if bar.type != "none":
        vizs.append(bar)
```

---

### ✅ Auction Games (4 types)
**Category Set:** `_AUCTION` ([visualization_builder.py:482](backend/src/api/visualization_builder.py#L482))

| Game Type | Visualizations | Notes |
|-----------|---------------|-------|
| `first_price_auction` | Bar ("Bidder Payoffs") + Simplex? | ✅ Shade below value |
| `second_price_auction` | Bar + Simplex? | ✅ Vickrey truthful bidding |
| `all_pay_auction` | Bar + Simplex? | ✅ War of attrition |
| `common_value_auction` | Bar + Simplex? | ✅ Winner's curse |

**Logic:** ([visualization_builder.py:567-573](backend/src/api/visualization_builder.py#L567-L573))
```python
elif gt in _AUCTION:
    bar = _build_bar_viz(solution, context, "Bidder Payoffs")
    if bar.type != "none":
        vizs.append(bar)
    simplex = _build_simplex_viz(solution, context)
    if simplex:
        vizs.append(simplex)
```

**Note:** Auction games could benefit from additional viz (bid distributions, revenue comparison), but current coverage is functional.

---

### ✅ Cooperative / Coalition Games (3 types)
**Category Set:** `_COOPERATIVE` ([visualization_builder.py:487](backend/src/api/visualization_builder.py#L487))

| Game Type | Visualizations | Notes |
|-----------|---------------|-------|
| `coalition_game` | Shapley Breakdown + Bar | ✅ Characteristic function |
| `cost_sharing_game` | Shapley Breakdown + Bar | ✅ Fair cost allocation |
| `voting_game` | Shapley Breakdown + Bar | ✅ Power indices |

**Logic:** ([visualization_builder.py:576-580](backend/src/api/visualization_builder.py#L576-L580))
```python
elif gt in _COOPERATIVE:
    vizs.append(_build_shapley_viz(context, solution))
    bar = _build_bar_viz(solution, context, "Player Values")
    if bar.type != "none":
        vizs.append(bar)
```

---

## Summary Statistics

| Category | Game Types | Visualization Types Used | Coverage |
|----------|-----------|-------------------------|----------|
| Classic 2×2 | 8 | Matrix, Bar, Simplex | ✅ 100% |
| Bargaining | 5 | Pareto Frontier, Bar, Tree | ✅ 100% |
| Sequential | 4 | Tree, Matrix, Bar | ✅ 100% |
| Repeated | 4 | Timeline, Matrix, Bar | ✅ 100% |
| Multi-Player | 4 | Matrix, Bar, Simplex | ✅ 100% |
| Signaling | 3 | Tree, Bar | ✅ 100% |
| Auction | 4 | Bar, Simplex | ✅ 100% |
| Cooperative | 3 | Shapley Breakdown, Bar | ✅ 100% |
| **TOTAL** | **35** | **7 unique types** | **✅ 100%** |

---

## Frontend Component Coverage

All 7 visualization types have corresponding React components:

1. ✅ **PayoffMatrix** - 2×2 or N×M grid with equilibrium highlighting
2. ✅ **LazyPayoffChart** - Recharts bar chart (lazy-loaded)
3. ✅ **GameTree** - D3/Canvas tree layout with equilibrium path
4. ✅ **ParetoFrontier** - Scatter plot with frontier line
5. ✅ **StrategyTimeline** - Line chart for repeated games
6. ✅ **StrategySimplex** - Probability bars for mixed strategies
7. ✅ **ShapleyBreakdown** - Value allocation table/chart

**Source:** [visualization-tabs.tsx:1-264](frontend/src/components/visualization/visualization-tabs.tsx#L1-L264)

---

## Fallback Logic

**Guaranteed visualization:** Every analysis returns **at least one** visualization ([visualization_builder.py:589-593](backend/src/api/visualization_builder.py#L589-L593)):

```python
# Ensure we always return something
if not vizs:
    vizs.append(Visualization(type="none", data={}))

# Remove duplicate "none" entries
vizs = [v for v in vizs if v.type != "none"] or [Visualization(type="none", data={})]
```

If backend returns `type="none"` or no visualizations, frontend shows:
```tsx
<EmptyState message="No visualizations available for this analysis." />
```

---

## Conditional Visualizations

Some visualizations only appear when relevant:

### Simplex (Mixed Strategy)
Only generated if `equilibrium.is_pure_strategy == False` ([visualization_builder.py:169-172](backend/src/api/visualization_builder.py#L169-L172)):
```python
if eq.is_pure_strategy:
    return None  # Don't show simplex for pure strategies
```

**Applies to:**
- Classic 2×2 games (e.g., Matching Pennies)
- Multi-player games (e.g., Volunteer's Dilemma)
- Auction games (e.g., All-Pay Auction)

### Bar Chart
Only generated if payoff data exists ([visualization_builder.py:151-153](backend/src/api/visualization_builder.py#L151-L153)):
```python
if not labels:
    return Visualization(type="none", data={})
```

Frontend also synthesizes a bar chart from equilibrium data if missing ([visualization-tabs.tsx:47-61](frontend/src/components/visualization/visualization-tabs.tsx#L47-L61)).

---

## Edge Cases Handled

### 1. Multi-Player Games (3+ players)
**Matrix Slicing:** For games with >2 players, matrix shows 2D slice with extra players fixed to default actions ([visualization_builder.py:112-122](backend/src/api/visualization_builder.py#L112-L122)):

```python
if len(context.players) > 2:
    extra = []
    for ep in context.players[2:]:
        actions = context.actions.get(ep.id, [])
        extra.append({
            "id": ep.id,
            "name": ep.label or ep.id,
            "actions": actions,
            "fixed_action": actions[0] if actions else "",
        })
    matrix_data["extra_players"] = extra
```

Frontend can render controls to change the slice (see [payoff-matrix.tsx](frontend/src/components/visualization/payoff-matrix.tsx)).

### 2. Missing Context
If `context=None` (e.g., cached session with no game context), builder falls back to bar chart from solution only ([visualization_builder.py:506-511](backend/src/api/visualization_builder.py#L506-L511)):

```python
if context is None:
    # No context: return bar chart from solution only
    bar = _build_bar_viz(solution, context, "Payoffs")
    if bar.type != "none":
        vizs.append(bar)
    return vizs or [Visualization(type="none", data={})]
```

### 3. Hybrid Games
Sequential bargaining games (Ultimatum, Alternating Offers) get **both** pareto frontier AND game tree ([visualization_builder.py:530-531](backend/src/api/visualization_builder.py#L530-L531)).

---

## Potential Enhancements

### Minor Gaps (Not Critical)
1. **Auction Revenue Comparison:** Could add viz comparing seller revenue across auction types
2. **Bid Distribution:** For auctions, could show bidding strategy curves
3. **Coalition Structure:** For cooperative games, could add coalition formation tree
4. **Bayesian Belief Updates:** For signaling games, could show posterior probability updates

### Current Status
**All 35 game types have functional, meaningful visualizations.** Enhancements above are "nice-to-have" but not required for MVP.

---

## Verification Checklist

✅ All 35 game types mapped to visualization logic
✅ All 7 visualization types implemented in frontend
✅ Fallback logic ensures no blank screens
✅ Multi-player games handled via slicing
✅ Mixed vs pure strategies handled conditionally
✅ Sequential + bargaining hybrid games get both viz types
✅ API contract matches frontend expectations ([VisualizationType](backend/src/models/responses.py#L13-L22) === [frontend types](frontend/src/types/analysis.ts#L50-L58))

---

## Conclusion

**✅ Visualization coverage is COMPLETE for all 35 game types.**

Every game type produces at least one meaningful visualization, with most producing 2-3 complementary views (e.g., matrix + bar, tree + bar, pareto + bar). The system gracefully handles edge cases (multi-player, missing data, hybrid games) and provides appropriate fallbacks.

The architecture is extensible: adding new visualization types requires:
1. Adding type to `VisualizationType` literal ([responses.py:13](backend/src/models/responses.py#L13))
2. Implementing builder in `visualization_builder.py`
3. Implementing React component
4. Adding case to `renderVisualization()` switch ([visualization-tabs.tsx:66](frontend/src/components/visualization/visualization-tabs.tsx#L66))
