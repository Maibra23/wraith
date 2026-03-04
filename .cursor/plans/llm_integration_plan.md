---
name: LLM Integration Plan
overview: Strategic plan to strengthen weak pipeline components by integrating LLM capabilities - either as complement to deterministic logic or full replacement.
todos:
  - id: phase1-payoff-llm
    content: Implement LLM-based payoff extraction for non-matrix games
    status: pending
  - id: phase2-solution-llm
    content: Add LLM solution generation for failing game types
    status: pending
  - id: phase3-context-llm
    content: Enhance context extraction with LLM augmentation
    status: pending
  - id: phase4-fallback-chain
    content: Implement deterministic-first with LLM fallback pattern
    status: pending
  - id: phase5-integration-test
    content: End-to-end testing of LLM-augmented pipeline
    status: pending
isProject: true
---

# LLM Integration Plan for Wraith Pipeline

## Executive Summary

Based on evaluation results (Average Score: 67.7/100), the pipeline has **two critical weaknesses** that require LLM integration:

| Component | Current Score | Target | Strategy |
|-----------|---------------|--------|----------|
| **payoff_extraction** | 29.8% | >70% | **LLM REPLACEMENT** for non-matrix games |
| **solution_quality** | 31.6% | >70% | **LLM AUGMENTATION** + solver fixes |
| context_understanding | 69.8% | >80% | LLM complement for edge cases |
| input_parsing | 84.1% | >90% | Minor LLM enhancement |
| explanation_clarity | 89.5% | >90% | Already LLM-based, minor tuning |
| classification | 100% | 100% | No change needed |

---

## Current Architecture (Before)

```
User Scenario
     │
     ▼
┌─────────────────┐
│  LLM: Parse     │ ──► GameContext (players, actions, payoffs, timing)
└─────────────────┘
     │
     ▼
┌─────────────────┐
│ Rules: Classify │ ──► GameType + confidence
└─────────────────┘
     │
     ▼
┌─────────────────┐
│ Deterministic:  │ ──► SolverResult (equilibrium, strategies)
│ Solve           │     ❌ FAILS for 6 game types (0% solution)
└─────────────────┘
     │
     ▼
┌─────────────────┐
│ Deterministic:  │ ──► VerificationResult
│ Verify          │
└─────────────────┘
     │
     ▼
┌─────────────────┐
│  LLM: Explain   │ ──► Explanation markdown
└─────────────────┘
```

**Problems:**
1. Parser extracts payoffs but solvers can't use them (schema mismatch)
2. Non-matrix games have no payoff visualization
3. 6 game types get 0% solution quality (solver bugs)
4. Context extraction misses key elements for complex games

---

## Target Architecture (After)

```
User Scenario
     │
     ▼
┌─────────────────────────────────────────┐
│  LLM: Parse (Enhanced)                  │
│  - Extract payoffs in MULTIPLE formats  │
│  - Infer BATNAs when missing            │
│  - Extract coalition values             │
│  - Infer sequential actions             │
└─────────────────────────────────────────┘
     │
     ▼
┌─────────────────┐
│ Rules: Classify │ (unchanged - 100% accuracy)
└─────────────────┘
     │
     ▼
┌─────────────────────────────────────────┐
│ HYBRID SOLVER LAYER                     │
│                                         │
│  ┌──────────────┐   ┌────────────────┐  │
│  │ Deterministic│   │ LLM Solver     │  │
│  │ Solver       │   │ (fallback)     │  │
│  │ (primary)    │   │                │  │
│  └──────┬───────┘   └───────┬────────┘  │
│         │                   │           │
│         ▼                   ▼           │
│  ┌──────────────────────────────────┐   │
│  │ Router: Try deterministic first, │   │
│  │ fallback to LLM if empty/invalid │   │
│  └──────────────────────────────────┘   │
└─────────────────────────────────────────┘
     │
     ▼
┌─────────────────────────────────────────┐
│ HYBRID PAYOFF EXTRACTION                │
│                                         │
│  Matrix games: Use visualization data   │
│  Sequential: LLM extracts from tree     │
│  Cooperative: LLM computes Shapley      │
│  Auctions: LLM derives bid equilibrium  │
│  Bargaining: LLM infers Nash solution   │
└─────────────────────────────────────────┘
     │
     ▼
┌─────────────────┐
│ Verify + LLM    │ (LLM validates non-standard solutions)
└─────────────────┘
     │
     ▼
┌─────────────────┐
│  LLM: Explain   │ (enhanced with payoff context)
└─────────────────┘
```

---

## Phase 1: LLM-Based Payoff Extraction (CRITICAL)

### Problem
- Current: 29.8% payoff_extraction accuracy
- 8 scenarios have 0% because no matrix visualization exists
- Sequential, cooperative, auction games need different payoff representations

### Solution: Multi-Format Payoff Extractor

**New Component:** `backend/src/llm/payoff_extractor.py`

```python
class LLMPayoffExtractor:
    """
    LLM-based payoff extraction for non-matrix game types.
    Complements deterministic extraction when visualization fails.
    """

    GAME_TYPE_PROMPTS = {
        "sequential": SEQUENTIAL_PAYOFF_PROMPT,
        "cooperative": COOPERATIVE_PAYOFF_PROMPT,
        "auction": AUCTION_PAYOFF_PROMPT,
        "bargaining": BARGAINING_PAYOFF_PROMPT,
    }

    async def extract_payoffs(
        self,
        scenario: str,
        game_type: str,
        context: GameContext,
        solution: SolverResult,
    ) -> PayoffStructure:
        """
        Extract payoffs using LLM when deterministic methods fail.

        Returns PayoffStructure with:
        - format: "matrix" | "game_tree" | "coalition" | "bid_curve" | "bargaining_split"
        - data: Structured payoff data appropriate for game type
        - confidence: LLM confidence in extraction
        """
        category = self._get_game_category(game_type)
        prompt = self.GAME_TYPE_PROMPTS.get(category, DEFAULT_PAYOFF_PROMPT)

        result = await self.llm.complete_json(
            prompt.format(
                scenario=scenario,
                game_type=game_type,
                players=context.players,
                actions=context.actions,
                solution=solution.model_dump() if solution else {},
            ),
            schema=PayoffStructure.model_json_schema(),
        )

        return PayoffStructure(**result)
```

### Prompts

**Sequential Games (Stackelberg, Entry Deterrence, Trust):**

```python
SEQUENTIAL_PAYOFF_PROMPT = """
Extract payoff structure for this sequential/extensive-form game.

SCENARIO:
{scenario}

GAME TYPE: {game_type}
PLAYERS: {players}

OUTPUT a game tree payoff structure:
{{
  "format": "game_tree",
  "data": {{
    "nodes": [
      {{"id": "root", "player": "Player1", "actions": ["action1", "action2"]}},
      {{"id": "n1", "player": "Player2", "parent": "root", "parent_action": "action1", "actions": [...]}},
      ...
    ],
    "terminal_payoffs": [
      {{"path": ["action1", "action2"], "payoffs": {{"Player1": X, "Player2": Y}}}},
      ...
    ]
  }},
  "confidence": 0.0-1.0
}}

Extract ALL terminal node payoffs. Infer reasonable values if not explicitly stated.
"""
```

**Cooperative Games (Coalition, Voting, Cost Sharing):**

```python
COOPERATIVE_PAYOFF_PROMPT = """
Extract coalition values for this cooperative game.

SCENARIO:
{scenario}

GAME TYPE: {game_type}
PLAYERS: {players}

OUTPUT coalition value structure:
{{
  "format": "coalition",
  "data": {{
    "coalition_values": {{
      "{{}}": 0,  // empty coalition
      "{{"Player1"}}": X,  // singleton coalitions
      "{{"Player2"}}": Y,
      "{{"Player1", "Player2"}}": Z,  // pairs
      "{{"Player1", "Player2", "Player3"}}": W,  // grand coalition
      ...
    }},
    "shapley_values": {{
      "Player1": A,
      "Player2": B,
      ...
    }}
  }},
  "confidence": 0.0-1.0
}}

Compute Shapley values if possible. For voting games, use Shapley-Shubik power index.
"""
```

**Auction Games:**

```python
AUCTION_PAYOFF_PROMPT = """
Extract bid equilibrium for this auction.

SCENARIO:
{scenario}

GAME TYPE: {game_type} (first_price_auction | second_price_auction | all_pay_auction)
PLAYERS: {players}

OUTPUT bid strategy structure:
{{
  "format": "bid_curve",
  "data": {{
    "auction_type": "{game_type}",
    "equilibrium_strategy": {{
      "first_price": "b(v) = (n-1)/n * v for uniform valuations",
      "second_price": "b(v) = v (truthful bidding)",
      "all_pay": "b(v) = (n-1)/n * v^(n-1) for uniform"
    }},
    "expected_payoffs": {{
      "winner": "v - b(v)",
      "loser": "0 (or -b for all-pay)"
    }},
    "sample_bids": [
      {{"valuation": 100, "optimal_bid": X, "expected_payoff": Y}}
    ]
  }},
  "confidence": 0.0-1.0
}}
"""
```

**Bargaining Games:**

```python
BARGAINING_PAYOFF_PROMPT = """
Extract bargaining solution for this negotiation.

SCENARIO:
{scenario}

GAME TYPE: {game_type}
PLAYERS: {players}

OUTPUT bargaining structure:
{{
  "format": "bargaining_split",
  "data": {{
    "total_surplus": X,
    "disagreement_point": {{"Player1": D1, "Player2": D2}},
    "batna": {{"Player1": B1, "Player2": B2}},
    "nash_solution": {{"Player1": N1, "Player2": N2}},
    "split_ratios": {{"Player1": 0.X, "Player2": 0.Y}},
    "reasoning": "Nash bargaining maximizes (u1 - d1)(u2 - d2)"
  }},
  "confidence": 0.0-1.0
}}

Infer BATNAs from context if not explicitly stated (e.g., "walks away with nothing" = 0).
"""
```

### Integration Point

**Modify:** `backend/src/api/visualization_builder.py`

```python
async def build_visualizations(
    context: GameContext,
    solution: SolverResult,
    classification: str,
    llm_service: LLMService,  # NEW: inject LLM service
) -> List[Visualization]:
    """Build visualizations with LLM fallback for non-matrix games."""

    visualizations = []
    category = _get_game_category(classification)

    # Try deterministic first
    if category == "classic_2x2" and context.payoffs:
        visualizations.append(_build_matrix_visualization(context, solution))

    # LLM fallback for non-matrix games
    elif category in ["sequential", "cooperative", "auction", "bargaining"]:
        extractor = LLMPayoffExtractor(llm_service)
        payoff_structure = await extractor.extract_payoffs(
            scenario=context.raw_scenario,
            game_type=classification,
            context=context,
            solution=solution,
        )
        visualizations.append(_build_visualization_from_llm(payoff_structure))

    return visualizations
```

---

## Phase 2: LLM-Augmented Solution Generation (CRITICAL)

### Problem
- Current: 31.6% solution_quality
- 6 game types have 0% (nash_bargaining, stackelberg, cost_sharing, voting, coalition, first_price_auction)
- Deterministic solvers fail due to missing context (BATNAs, actions, coalition values)

### Solution: Hybrid Solver with LLM Fallback

**New Component:** `backend/src/solvers/llm_solver.py`

```python
class LLMSolver:
    """
    LLM-based solver for game types where deterministic solvers fail.
    Used as fallback when primary solver returns empty/invalid result.
    """

    SOLVER_PROMPTS = {
        "nash_bargaining": NASH_BARGAINING_SOLVER_PROMPT,
        "stackelberg": STACKELBERG_SOLVER_PROMPT,
        "entry_deterrence": ENTRY_DETERRENCE_SOLVER_PROMPT,
        "cost_sharing_game": SHAPLEY_SOLVER_PROMPT,
        "voting_game": VOTING_POWER_SOLVER_PROMPT,
        "coalition_game": COALITION_SOLVER_PROMPT,
        "first_price_auction": AUCTION_SOLVER_PROMPT,
        "second_price_auction": AUCTION_SOLVER_PROMPT,
        "all_pay_auction": AUCTION_SOLVER_PROMPT,
    }

    async def solve(
        self,
        context: GameContext,
        game_type: str,
    ) -> SolverResult:
        """
        Generate solution using LLM reasoning.

        The LLM is instructed to:
        1. Identify the correct solution concept
        2. Show mathematical reasoning
        3. Compute equilibrium/allocation
        4. Provide actionable recommendation
        """
        prompt = self.SOLVER_PROMPTS.get(game_type, GENERIC_SOLVER_PROMPT)

        result = await self.llm.complete_json(
            prompt.format(
                scenario=context.raw_scenario,
                players=context.players,
                actions=context.actions,
                payoffs=context.payoffs,
                outside_options=context.outside_options,
                timing=context.timing,
            ),
            schema=LLMSolverOutput.model_json_schema(),
        )

        return self._convert_to_solver_result(result)
```

### Key Solver Prompts

**Nash Bargaining Solver:**

```python
NASH_BARGAINING_SOLVER_PROMPT = """
Solve this Nash bargaining problem.

SCENARIO:
{scenario}

PLAYERS: {players}
OUTSIDE OPTIONS (BATNAs): {outside_options}

TASK: Compute the Nash bargaining solution.

The Nash bargaining solution maximizes the Nash product:
  max (u1 - d1)(u2 - d2)
where d1, d2 are disagreement points (BATNAs).

If BATNAs not given, infer from context:
- "walks away with nothing" → BATNA = 0
- "can get X elsewhere" → BATNA = X
- No mention → assume BATNA = 0

OUTPUT:
{{
  "solution_concept": "nash_bargaining",
  "reasoning": "Step-by-step calculation",
  "batnas_used": {{"Player1": D1, "Player2": D2}},
  "total_surplus": X,
  "nash_solution": {{"Player1": N1, "Player2": N2}},
  "equilibrium": {{
    "type": "bargaining_solution",
    "strategies": {{"Player1": "Accept N1", "Player2": "Accept N2"}},
    "payoffs": {{"Player1": N1, "Player2": N2}}
  }},
  "recommended_strategy": "Clear action advice",
  "expected_outcome": "What happens if both follow this"
}}
"""
```

**Stackelberg/Sequential Solver:**

```python
STACKELBERG_SOLVER_PROMPT = """
Solve this Stackelberg/sequential game using backward induction.

SCENARIO:
{scenario}

PLAYERS: {players} (first player is leader, second is follower)
TIMING: {timing}

TASK: Find the Subgame Perfect Nash Equilibrium (SPNE).

Method - Backward Induction:
1. Start at final decision nodes
2. Determine optimal response for follower given each leader action
3. Leader anticipates follower's best response
4. Leader chooses action maximizing their payoff given follower's response

OUTPUT:
{{
  "solution_concept": "subgame_perfect_equilibrium",
  "reasoning": "Backward induction steps",
  "leader": "Player name",
  "follower": "Player name",
  "follower_best_responses": {{
    "if_leader_does_X": "follower_does_A",
    "if_leader_does_Y": "follower_does_B"
  }},
  "equilibrium": {{
    "type": "spne",
    "strategies": {{"Leader": "optimal_action", "Follower": "best_response"}},
    "payoffs": {{"Leader": X, "Follower": Y}}
  }},
  "recommended_strategy": "What the leader should do",
  "expected_outcome": "The equilibrium path"
}}
"""
```

**Cooperative/Shapley Solver:**

```python
SHAPLEY_SOLVER_PROMPT = """
Compute the Shapley value allocation for this cooperative game.

SCENARIO:
{scenario}

PLAYERS: {players}

TASK: Compute fair allocation using Shapley value.

Shapley value formula:
φ_i = Σ [|S|!(n-|S|-1)!/n!] * [v(S∪{{i}}) - v(S)]

For each player, consider their marginal contribution to each possible coalition.

OUTPUT:
{{
  "solution_concept": "shapley_value",
  "reasoning": "Coalition value analysis and marginal contributions",
  "coalition_values": {{
    "{{}}": 0,
    // all subsets...
  }},
  "marginal_contributions": {{
    "Player1": [...],
    "Player2": [...],
  }},
  "shapley_values": {{"Player1": X, "Player2": Y, ...}},
  "equilibrium": {{
    "type": "cooperative_solution",
    "strategies": {{"Player1": "Claim X", ...}},
    "payoffs": {{"Player1": X, ...}}
  }},
  "recommended_strategy": "How to split fairly",
  "expected_outcome": "The fair allocation"
}}
"""
```

### Integration: Hybrid Solver Factory

**Modify:** `backend/src/solvers/factory.py`

```python
class HybridSolverFactory:
    """
    Solver factory with LLM fallback for failing game types.
    Pattern: Try deterministic first, fall back to LLM if result is empty/invalid.
    """

    LLM_FALLBACK_TYPES = {
        "nash_bargaining",
        "stackelberg",
        "entry_deterrence",
        "cost_sharing_game",
        "voting_game",
        "coalition_game",
        "first_price_auction",
        "second_price_auction",
        "all_pay_auction",
    }

    def __init__(self, llm_service: LLMService):
        self.deterministic_factory = SolverFactory()
        self.llm_solver = LLMSolver(llm_service)

    async def solve(
        self,
        context: GameContext,
        game_type: str,
    ) -> SolverResult:
        """
        Hybrid solve: deterministic first, LLM fallback.
        """
        # Try deterministic solver first
        try:
            result = self.deterministic_factory.solve(context, game_type)

            # Validate result
            if self._is_valid_result(result, game_type):
                return result

        except Exception as e:
            logger.warning(f"Deterministic solver failed: {e}")

        # Fallback to LLM for known problematic types
        if game_type in self.LLM_FALLBACK_TYPES:
            logger.info(f"Using LLM solver fallback for {game_type}")
            return await self.llm_solver.solve(context, game_type)

        # Return empty result if no fallback
        return SolverResult(
            recommended_strategy="Unable to compute solution",
            expected_outcome="Analysis incomplete",
            equilibrium=None,
        )

    def _is_valid_result(self, result: SolverResult, game_type: str) -> bool:
        """Check if deterministic result is usable."""
        if not result:
            return False
        if not result.equilibrium:
            return False
        if not result.equilibrium.payoffs:
            return False
        # Game-specific validation
        if game_type in ["nash_bargaining"] and not result.equilibrium.payoffs:
            return False
        return True
```

---

## Phase 3: Enhanced Context Extraction (HIGH)

### Problem
- Current: 69.8% context_understanding
- Missing: BATNAs, coalition values, sequential actions, timing signals

### Solution: Enhanced Parse Prompt

**Modify:** `backend/src/llm/prompts/parse.py`

Add explicit extraction for problematic fields:

```python
ENHANCED_PARSE_PROMPT = """
Extract game-theoretic structure from this scenario.

SCENARIO:
{scenario}

Extract ALL of the following. Infer reasonable values if not explicitly stated.

## 1. PLAYERS
- List all decision-makers
- Their roles and relationships

## 2. ACTIONS
- What choices does each player have?
- For sequential games: Who moves first? What do they observe?

## 3. PAYOFFS
- Extract explicit payoffs if given
- For matrix games: (row_payoff, col_payoff) format
- For sequential: terminal node payoffs
- For cooperative: coalition values

## 4. TIMING (CRITICAL - often missed)
- "simultaneous": Players choose without knowing others' choices
- "sequential": One player moves first, others observe and respond
- Look for keywords: "first", "then", "after seeing", "without knowing"

## 5. OUTSIDE OPTIONS / BATNAs (CRITICAL for bargaining)
- What happens if no agreement?
- What can each player get by walking away?
- Infer from context: "nothing" = 0, "sell elsewhere for $X" = X

## 6. COALITION VALUES (for cooperative games)
- What can subgroups achieve together?
- What's the value of the grand coalition?

## 7. INFORMATION STRUCTURE
- What does each player know when deciding?
- Private information? Signals?

OUTPUT (JSON):
{{
  "players": ["Player1", "Player2", ...],
  "actions": {{
    "Player1": ["action1", "action2"],
    "Player2": ["action1", "action2"]
  }},
  "payoffs": {{
    "(action1, action1)": [X, Y],
    ...
  }},
  "timing": "simultaneous" | "sequential",
  "move_order": ["Player1", "Player2"] | null,
  "outside_options": {{
    "Player1": X,  // BATNA
    "Player2": Y
  }},
  "coalition_values": {{
    "{{"Player1"}}": X,
    "{{"Player1", "Player2"}}": Y,
    ...
  }} | null,
  "information": "perfect" | "imperfect" | "incomplete",
  "confidence": 0.0-1.0,
  "inferred_fields": ["list of fields that were inferred, not explicit"]
}}
"""
```

---

## Phase 4: Implementation Roadmap

### Week 1: Foundation

| Day | Task | Files |
|-----|------|-------|
| 1-2 | Create LLMPayoffExtractor class | `backend/src/llm/payoff_extractor.py` |
| 3 | Create payoff extraction prompts | `backend/src/llm/prompts/payoff.py` |
| 4 | Integrate with visualization_builder | `backend/src/api/visualization_builder.py` |
| 5 | Unit tests for payoff extraction | `backend/tests/test_payoff_extractor.py` |

### Week 2: Solver Integration

| Day | Task | Files |
|-----|------|-------|
| 1-2 | Create LLMSolver class | `backend/src/solvers/llm_solver.py` |
| 3 | Create solver prompts | `backend/src/llm/prompts/solve.py` |
| 4 | Create HybridSolverFactory | `backend/src/solvers/factory.py` |
| 5 | Integration with Analyzer | `backend/src/core/analyzer.py` |

### Week 3: Context Enhancement

| Day | Task | Files |
|-----|------|-------|
| 1-2 | Enhance parse prompt | `backend/src/llm/prompts/parse.py` |
| 3 | Add BATNA inference | `backend/src/llm/service.py` |
| 4 | Add coalition value extraction | `backend/src/llm/service.py` |
| 5 | Integration tests | `backend/tests/integration/` |

### Week 4: Testing & Refinement

| Day | Task | Files |
|-----|------|-------|
| 1-2 | Run full E2E evaluation | `tests/e2e_diagnostic/` |
| 3 | Tune prompts based on results | `backend/src/llm/prompts/` |
| 4 | Performance optimization | All |
| 5 | Documentation | `docs/` |

---

## Phase 5: Success Metrics

### Target Scores After Integration

| Component | Before | Target | Method |
|-----------|--------|--------|--------|
| payoff_extraction | 29.8% | **>70%** | LLM extraction for non-matrix |
| solution_quality | 31.6% | **>60%** | Hybrid solver with LLM fallback |
| context_understanding | 69.8% | **>80%** | Enhanced parse prompt |
| input_parsing | 84.1% | >90% | Minor prompt tuning |
| explanation_clarity | 89.5% | >90% | Already good |
| classification | 100% | 100% | No change |
| **Average** | **67.7%** | **>80%** | |

### Game Type Specific Targets

| Game Type | Current Solution | Target | Method |
|-----------|------------------|--------|--------|
| nash_bargaining | 0% | >50% | LLM solver with BATNA inference |
| stackelberg | 0% | >50% | LLM backward induction |
| cost_sharing_game | 0% | >50% | LLM Shapley computation |
| voting_game | 0% | >50% | LLM power index |
| coalition_game | 0% | >50% | LLM coalition analysis |
| first_price_auction | 0% | >50% | LLM bid equilibrium |

---

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| LLM latency increases response time | Cache common game type solutions; async processing |
| LLM produces incorrect math | Deterministic verification step; confidence thresholds |
| LLM costs increase | Use smaller model (Qwen3-4B) for extraction; cache |
| Prompt injection via scenario | Sanitize inputs; structured output only |
| Fallback creates inconsistency | Log which solver was used; surface in metadata |

---

## File Changes Summary

### New Files
- `backend/src/llm/payoff_extractor.py` - LLM payoff extraction
- `backend/src/llm/prompts/payoff.py` - Payoff extraction prompts
- `backend/src/llm/prompts/solve.py` - LLM solver prompts
- `backend/src/solvers/llm_solver.py` - LLM-based solver

### Modified Files
- `backend/src/solvers/factory.py` - Add HybridSolverFactory
- `backend/src/api/visualization_builder.py` - Integrate LLM payoff extraction
- `backend/src/core/analyzer.py` - Use hybrid solver
- `backend/src/llm/prompts/parse.py` - Enhanced context extraction
- `backend/src/llm/service.py` - Add new extraction methods
- `backend/src/api/dependencies.py` - Wire new components

---

## Decision Points

### 1. Full LLM vs Hybrid for Solvers?

**Recommendation: Hybrid (deterministic-first, LLM-fallback)**

Rationale:
- Deterministic solvers are fast and verified
- LLM only needed for 6 failing game types
- Maintains trust for working game types

### 2. Which LLM model for solving?

**Recommendation: Same model as parsing (Qwen3-4B/8B)**

Rationale:
- Already loaded in memory
- Sufficient for game theory reasoning
- No additional latency from model switching

### 3. How to handle LLM solver failures?

**Recommendation: Graceful degradation with warning**

```python
if not llm_result.is_valid():
    return SolverResult(
        recommended_strategy="Analysis requires more information",
        expected_outcome="Consider providing explicit payoffs",
        warnings=["LLM solver could not compute equilibrium"]
    )
```

---

## Next Steps

1. **Approve this plan** or request modifications
2. **Start Phase 1**: LLM payoff extraction (highest impact)
3. **Fix backend HTTP 500 errors** (blocking all testing)
4. **Increase rate limit** for testing (RATE_LIMIT_ANALYZE=120/minute)

Ready to implement when you give the go-ahead.


  Critical Components to Address
  ┌───────────────────────┬───────┬──────────────────────────────────────┐
  │       Component       │ Score │               Strategy               │
  ├───────────────────────┼───────┼──────────────────────────────────────┤
  │ payoff_extraction     │ 29.8% │ LLM REPLACEMENT for non-matrix games │
  ├───────────────────────┼───────┼──────────────────────────────────────┤
  │ solution_quality      │ 31.6% │ Hybrid: Deterministic + LLM fallback │
  ├───────────────────────┼───────┼──────────────────────────────────────┤
  │ context_understanding │ 69.8% │ Enhanced parse prompt                │
  └───────────────────────┴───────┴──────────────────────────────────────┘
  Key New Components

  1. LLMPayoffExtractor - Extracts payoffs from game trees, coalitions, auctions, bargaining
  2. LLMSolver - Fallback solver for 6 failing game types (nash_bargaining, stackelberg, cooperative,  
  auctions)
  3. HybridSolverFactory - Tries deterministic first, falls back to LLM

  Architecture Pattern

  Scenario → Parse (LLM) → Classify (Rules) → Solve (Hybrid) → Verify → Explain (LLM)
                                                 │
                                      ┌──────────┴──────────┐
                                      │                     │
                                Deterministic          LLM Fallback
                                (if valid)             (if empty/fail)

  Target Improvement
  ┌───────────────────┬────────┬───────┐
  │      Metric       │ Before │ After │
  ├───────────────────┼────────┼───────┤
  │ payoff_extraction │ 29.8%  │ >70%  │
  ├───────────────────┼────────┼───────┤
  │ solution_quality  │ 31.6%  │ >60%  │
  ├───────────────────┼────────┼───────┤
  │ Average Score     │ 67.7%  │ >80%  │
  └───────────────────┴────────┴───────┘