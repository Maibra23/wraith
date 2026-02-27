# Wraith LLM Pipeline Enhancement Plan

## Overview

This document outlines the implementation plan for enhancing Wraith's LLM pipeline with Qwen3 thinking mode, improved payoff inference, and game-theoretic optimizations. Execute after Round 2 classification tests pass (95%+ accuracy).

**Core Principle:** LLM for language, deterministic code for math.

**Key Changes:**
- Two-phase parsing (thinking ON then thinking OFF)
- 8B model as primary, 4B as fallback
- Payoff ordinal reasoning when explicit values missing
- Game-theoretic validation and calibration

---

## Phase 1: Model Configuration Update

### 1.1 Switch Primary/Fallback Models

**File:** `backend/src/llm/config.py`

**Change:**
```python
# BEFORE
WRAITH_PRIMARY_MODEL = "Qwen3-4B-Instruct-2507-F16.gguf"
WRAITH_FALLBACK_MODEL = "Qwen3-8B-Q8_0.gguf"

# AFTER
WRAITH_PRIMARY_MODEL = "Qwen3-8B-Q8_0.gguf"      # Main: higher quality reasoning
WRAITH_FALLBACK_MODEL = "Qwen3-4B-Instruct-2507-F16.gguf"  # Backup: faster, CPU-friendly
```

**Why:** The 8B model provides better reasoning quality for complex game theory scenarios. The 4B model serves as a fast fallback for CPU-only environments or when GPU memory is constrained.

**Verification:** After change, run `python -c "from backend.src.llm.config import get_llm_config; print(get_llm_config())"` to confirm.

---

### 1.2 Add Thinking Mode Configuration

**File:** `backend/src/llm/config.py`

**Add:**
```python
# Thinking mode settings
WRAITH_THINKING_MODE_DEFAULT = True  # ON by default for all LLM calls
WRAITH_THINKING_PHASE_A = True       # Understanding phase: always ON
WRAITH_THINKING_PHASE_B = False      # Extraction phase: always OFF
```

**Why:** Thinking mode (`<think>...</think>` tags) enables explicit reasoning chains. Phase A (understanding) benefits from step-by-step reasoning. Phase B (JSON extraction) needs clean, structured output without reasoning tokens polluting the JSON.

---

## Phase 2: Two-Phase Parse Architecture

### 2.1 Overview

**Current flow:**
```
scenario --> single LLM call --> GameContext JSON
```

**New flow:**
```
scenario --> Phase A (thinking ON) --> semantic summary
         --> Phase B (thinking OFF) --> GameContext JSON
```

**Why:** Game theory scenarios contain subtle cues (power dynamics, information asymmetries, ordinal payoff relationships) that benefit from explicit reasoning before structured extraction. Separating phases prevents JSON parse errors from mixed reasoning/structure output.

---

### 2.2 Create Phase A Prompt

**File:** `backend/src/llm/prompts/parse_phase_a.py` (NEW FILE)

```python
"""
Phase A: Semantic Understanding with Thinking Mode

Purpose: Extract semantic meaning, relationships, and ordinal structure
         before formalizing into JSON.
"""

PHASE_A_SYSTEM_PROMPT = """You are a game theory expert analyzing strategic scenarios.

Your task is to deeply understand the scenario and extract:
1. Player roles and relationships
2. Timing structure (who moves when)
3. Information structure (who knows what)
4. Payoff ordinal relationships (who prefers what outcomes)
5. Power dynamics and outside options

Think step-by-step. Use <think>...</think> tags for your reasoning.

OUTPUT FORMAT:
After your thinking, provide a structured summary with these sections:

## Players
- List each player with their role and objectives

## Timing
- Simultaneous: players choose without knowing other's choice
- Sequential: one player observes before choosing
- Repeated: interaction happens multiple times

## Information
- Complete: everyone knows everything
- Incomplete: some player types/values are private
- Asymmetric: one player knows more than another

## Payoff Structure
- For each player, rank outcomes from best to worst
- Use ordinal notation: "Player A: outcome1 > outcome2 > outcome3"
- Identify classic structures if present:
  - T > R > P > S = Prisoner's Dilemma
  - R > T > P > S = Stag Hunt
  - T > R > S > P = Chicken
  - R > T, S > P = Harmony

## Outside Options
- What can each player get by walking away?
- BATNA (Best Alternative to Negotiated Agreement) if applicable

## Key Dynamics
- Power imbalances
- Commitment mechanisms
- Reputation effects
- Time pressure
"""

PHASE_A_USER_PROMPT = """Analyze this strategic scenario:

{scenario}

Think carefully about the game-theoretic structure before providing your summary."""


def build_phase_a_prompt(scenario: str) -> dict:
    """Build Phase A prompt for semantic understanding."""
    return {
        "system": PHASE_A_SYSTEM_PROMPT,
        "user": PHASE_A_USER_PROMPT.format(scenario=scenario),
        "enable_thinking": True,
    }
```

**Why:** Phase A establishes semantic grounding. The explicit sections guide the model to extract game-theoretic primitives that Phase B will formalize. The ordinal payoff structure section is critical for handling qualitative descriptions.

---

### 2.3 Create Phase B Prompt

**File:** `backend/src/llm/prompts/parse_phase_b.py` (NEW FILE)

```python
"""
Phase B: Structured JSON Extraction

Purpose: Convert semantic understanding into validated GameContext JSON.
         Thinking mode OFF to ensure clean JSON output.
"""

from .schemas import GAME_CONTEXT_SCHEMA

PHASE_B_SYSTEM_PROMPT = """You are a JSON extraction specialist for game theory.

You will receive:
1. An original scenario
2. A semantic analysis of that scenario

Your task: Convert the analysis into valid JSON matching the schema exactly.

RULES:
- Output ONLY valid JSON, no explanation or commentary
- Use the semantic analysis to populate fields accurately
- For payoffs without explicit values, use ordinal-preserving defaults:
  - Best outcome: 4
  - Good outcome: 3
  - Bad outcome: 1
  - Worst outcome: 0
- Preserve the ordinal structure identified in the analysis
- If information is missing, use null (not empty string)

SCHEMA:
{schema}
"""

PHASE_B_USER_PROMPT = """Original scenario:
{scenario}

Semantic analysis:
{phase_a_output}

Extract the GameContext JSON:"""


def build_phase_b_prompt(scenario: str, phase_a_output: str) -> dict:
    """Build Phase B prompt for JSON extraction."""
    return {
        "system": PHASE_B_SYSTEM_PROMPT.format(schema=GAME_CONTEXT_SCHEMA),
        "user": PHASE_B_USER_PROMPT.format(
            scenario=scenario,
            phase_a_output=phase_a_output
        ),
        "enable_thinking": False,  # Critical: OFF for clean JSON
    }
```

**Why:** Phase B is purely mechanical—converting the semantic understanding into structured JSON. Thinking mode OFF prevents `<think>` tags from appearing in the JSON output, which would cause parse failures.

---

### 2.4 Update LLM Service for Two-Phase Parsing

**File:** `backend/src/llm/service.py`

**Modify `parse_scenario` method:**

```python
async def parse_scenario(self, scenario: str) -> GameContext:
    """
    Two-phase parsing:
    - Phase A: Semantic understanding (thinking ON)
    - Phase B: JSON extraction (thinking OFF)
    """
    # Estimate complexity for token budgets
    complexity = self._estimate_complexity(scenario)
    token_budget = THINKING_TOKEN_BUDGETS[complexity]

    # Phase A: Understanding
    phase_a_prompt = build_phase_a_prompt(scenario)
    phase_a_output = await self.provider.complete(
        system=phase_a_prompt["system"],
        user=phase_a_prompt["user"],
        enable_thinking=True,
        temperature=0.3,  # Lower for consistent reasoning
        max_tokens=token_budget["think"],
    )

    # Extract ordinal structure from Phase A (for validation later)
    inferred_ordinal = self._extract_ordinal_structure(phase_a_output)

    # Phase B: Extraction
    phase_b_prompt = build_phase_b_prompt(scenario, phase_a_output)
    game_context_json = await self.provider.complete_json(
        system=phase_b_prompt["system"],
        user=phase_b_prompt["user"],
        schema=GAME_CONTEXT_SCHEMA,
        enable_thinking=False,
        temperature=0.1,  # Very low for deterministic structure
        max_tokens=token_budget["output"],
    )

    # Parse and validate
    context = GameContext.from_dict(game_context_json)
    context.raw_scenario = scenario
    context.inferred_ordinal_structure = inferred_ordinal

    # Check if payoffs were inferred vs explicit
    if self._payoffs_were_inferred(scenario, context):
        context.ambiguities.append({
            "type": "inferred_payoffs",
            "message": "Payoff values inferred from qualitative description. "
                      "For precise analysis, specify numeric outcomes.",
            "inferred_structure": inferred_ordinal,
        })

    return context
```

**Why:** This implements the core two-phase architecture. Phase A extracts semantic meaning with reasoning; Phase B converts to JSON without reasoning contamination. The complexity estimator (next section) optimizes token budgets.

---

## Phase 3: Complexity Estimator

### 3.1 Add Complexity Estimation

**File:** `backend/src/llm/service.py`

**Add method:**

```python
from typing import Literal

def _estimate_complexity(self, scenario: str) -> Literal["simple", "moderate", "complex"]:
    """
    Estimate scenario complexity to optimize token budgets.

    Simple: Clear 2-player, explicit payoffs, obvious game type
    Moderate: Some ambiguity, implicit payoffs, standard game type
    Complex: Multi-player, information asymmetry, repeated, unusual structure
    """
    scenario_lower = scenario.lower()

    complexity_indicators = {
        "length": len(scenario) > 500,
        "multi_player": scenario.count("player") > 2 or "players" in scenario_lower,
        "information_asymmetry": any(kw in scenario_lower for kw in [
            "doesn't know", "can't observe", "private information",
            "hidden", "uncertain about", "believes"
        ]),
        "sequential": any(kw in scenario_lower for kw in [
            "first", "then", "after", "observes", "responds", "before"
        ]),
        "repeated": any(kw in scenario_lower for kw in [
            "repeated", "every day", "ongoing", "long-term", "iterated",
            "multiple rounds", "indefinitely"
        ]),
        "signaling": any(kw in scenario_lower for kw in [
            "signal", "credential", "reputation", "type", "reveal"
        ]),
        "coalition": any(kw in scenario_lower for kw in [
            "coalition", "alliance", "partnership", "voting", "shapley"
        ]),
        "bargaining": any(kw in scenario_lower for kw in [
            "negotiate", "bargain", "offer", "counter-offer", "split"
        ]),
    }

    score = sum(complexity_indicators.values())

    if score >= 4:
        return "complex"
    elif score >= 2:
        return "moderate"
    else:
        return "simple"
```

**Why:** Different scenarios need different amounts of reasoning. Simple 2x2 games with explicit payoffs don't need 1024 thinking tokens. Complex multi-player signaling games do. This optimizes latency without sacrificing quality.

---

### 3.2 Define Token Budgets

**File:** `backend/src/llm/config.py`

**Add:**

```python
# Token budgets by complexity level
THINKING_TOKEN_BUDGETS = {
    "simple": {
        "think": 256,    # Brief reasoning sufficient
        "output": 512,   # Standard GameContext
    },
    "moderate": {
        "think": 512,    # More reasoning needed
        "output": 768,   # Larger context possible
    },
    "complex": {
        "think": 1024,   # Full reasoning chain
        "output": 1024,  # Complex multi-player contexts
    },
}
```

**Why:** Adaptive token budgets balance quality and latency. Simple scenarios complete in ~1s; complex scenarios may need ~3s but get thorough analysis.

---

## Phase 4: Temperature Strategy

### 4.1 Define Per-Phase Temperatures

**File:** `backend/src/llm/config.py`

**Add:**

```python
# Temperature settings by task type
LLM_TEMPERATURES = {
    "parse_phase_a": 0.3,      # Reasoning: consistent logic chains
    "parse_phase_b": 0.1,      # JSON extraction: deterministic
    "disambiguate": 0.2,       # Classification: constrained choice
    "explain": 0.5,            # Explanation: natural language fluency
    "failure_explain": 0.4,    # Error explanation: clear but varied
}
```

**Why:**
- **Phase A (0.3):** Needs consistent reasoning but some flexibility for interpretation
- **Phase B (0.1):** JSON structure must be deterministic; payoff orderings must be consistent
- **Disambiguation (0.2):** Choosing between candidates is constrained; slight flexibility for edge cases
- **Explanation (0.5):** User-facing text benefits from natural variation
- **Failure explanation (0.4):** Clear error messages with some phrasing variety

---

### 4.2 Apply Temperatures in Service Methods

**File:** `backend/src/llm/service.py`

**Update all LLM calls to use configured temperatures:**

```python
from .config import LLM_TEMPERATURES

# In parse_scenario Phase A:
temperature=LLM_TEMPERATURES["parse_phase_a"]

# In parse_scenario Phase B:
temperature=LLM_TEMPERATURES["parse_phase_b"]

# In disambiguate_classification:
temperature=LLM_TEMPERATURES["disambiguate"]

# In explain_solution:
temperature=LLM_TEMPERATURES["explain"]
```

**Why:** Centralizes temperature configuration for consistency and easy tuning.

---

## Phase 5: Confidence Calibration by Game Type

### 5.1 Define Per-Type Thresholds

**File:** `backend/src/game_theory/rules.py`

**Add:**

```python
# Disambiguation thresholds by game type
# Lower threshold = more likely to trigger LLM disambiguation
DISAMBIGUATION_THRESHOLDS = {
    # Low ambiguity types - trust rules
    "matching_pennies": 0.50,
    "ultimatum_game": 0.50,
    "first_price_auction": 0.50,
    "second_price_auction": 0.50,

    # Medium ambiguity - standard threshold
    "stackelberg_competition": 0.60,
    "entry_deterrence": 0.60,
    "nash_bargaining": 0.60,
    "trust_game": 0.60,

    # High ambiguity - need more certainty before trusting rules
    "prisoners_dilemma": 0.70,      # Often confused with Chicken, Stag Hunt
    "stag_hunt": 0.70,              # Often confused with PD, Coordination
    "chicken": 0.70,                # Often confused with PD
    "coordination": 0.65,           # Often confused with Stag Hunt
    "battle_of_the_sexes": 0.65,    # Often confused with Coordination

    # Bargaining variants - often confused with each other
    "alternating_offers": 0.65,
    "divide_dollar": 0.65,

    # Default for unlisted types
    "default": 0.60,
}

def get_disambiguation_threshold(game_type: str) -> float:
    """Get the confidence threshold for triggering LLM disambiguation."""
    return DISAMBIGUATION_THRESHOLDS.get(
        game_type,
        DISAMBIGUATION_THRESHOLDS["default"]
    )
```

**Why:** Some game types have overlapping structural signatures:
- PD vs Chicken vs Stag Hunt differ only in payoff orderings
- Nash Bargaining vs Alternating Offers differ only in timing
- Rules alone struggle with these; higher thresholds trigger LLM help more often for ambiguous types.

---

### 5.2 Update Classification Logic

**File:** `backend/src/game_theory/rules.py`

**Modify `classify` method:**

```python
def classify(self, context: GameContext) -> ClassificationResult:
    """Classify with per-type confidence thresholds."""
    result = self._rule_based_classify(context)

    # Get type-specific threshold
    threshold = get_disambiguation_threshold(result.game_type.value)

    if result.confidence < threshold:
        # Trigger LLM disambiguation
        result.needs_disambiguation = True
        result.disambiguation_candidates = self._get_top_candidates(context, n=3)

    return result
```

**Why:** A 0.65 confidence for Prisoner's Dilemma should trigger disambiguation (threshold 0.70), but 0.55 for Matching Pennies should not (threshold 0.50). This calibrates the system to its actual confusion patterns.

---

## Phase 6: Domain-Specific Validation

### 6.1 Create Game-Theoretic Validator

**File:** `backend/src/llm/validators.py` (NEW FILE)

```python
"""
Domain-specific validation for GameContext.

Ensures game-theoretic consistency beyond JSON schema validation.
"""

from typing import List, Dict, Any
from itertools import product


class GameTheoreticValidator:
    """Validates GameContext for game-theoretic consistency."""

    def validate(self, context: "GameContext") -> List[str]:
        """
        Run all validation checks.
        Returns list of error messages (empty if valid).
        """
        errors = []
        errors.extend(self._validate_payoff_completeness(context))
        errors.extend(self._validate_information_structure(context))
        errors.extend(self._validate_timing_consistency(context))
        errors.extend(self._validate_bargaining_requirements(context))
        errors.extend(self._validate_ordinal_consistency(context))
        return errors

    def _validate_payoff_completeness(self, context: "GameContext") -> List[str]:
        """Check if all action combinations have payoffs."""
        errors = []

        if context.timing == "simultaneous" and len(context.players) == 2:
            # For 2-player simultaneous, need payoff for each action combination
            if context.actions:
                p1_actions = context.actions.get(context.players[0]["id"], [])
                p2_actions = context.actions.get(context.players[1]["id"], [])
                expected_outcomes = len(p1_actions) * len(p2_actions)

                if len(context.payoffs) < expected_outcomes * 2:  # 2 payoffs per outcome
                    errors.append(
                        f"Incomplete payoffs: expected {expected_outcomes} outcomes "
                        f"({len(p1_actions)}x{len(p2_actions)}), "
                        f"got {len(context.payoffs) // 2}"
                    )

        return errors

    def _validate_information_structure(self, context: "GameContext") -> List[str]:
        """Check information structure consistency."""
        errors = []
        scenario_lower = context.raw_scenario.lower()

        if context.information == "incomplete":
            # Incomplete info should have type/signal indicators
            has_type_signal = any(kw in scenario_lower for kw in [
                "type", "signal", "private", "hidden", "uncertain", "believes"
            ])
            if not has_type_signal:
                errors.append(
                    "Information marked 'incomplete' but no type/signal structure detected. "
                    "Verify information classification."
                )

        if context.information == "complete":
            # Complete info shouldn't have hidden information
            has_hidden = any(kw in scenario_lower for kw in [
                "doesn't know", "can't observe", "hidden", "private information"
            ])
            if has_hidden:
                errors.append(
                    "Information marked 'complete' but hidden information detected. "
                    "Consider 'incomplete' or 'asymmetric'."
                )

        return errors

    def _validate_timing_consistency(self, context: "GameContext") -> List[str]:
        """Check timing structure consistency."""
        errors = []
        scenario_lower = context.raw_scenario.lower()

        if context.timing == "sequential":
            # Sequential should have order indicators
            has_order = any(kw in scenario_lower for kw in [
                "first", "then", "after", "before", "observes", "responds"
            ])
            if not has_order:
                errors.append(
                    "Timing marked 'sequential' but no move order detected. "
                    "Verify timing classification."
                )

        if context.timing == "repeated":
            # Repeated should have iteration indicators
            has_iteration = any(kw in scenario_lower for kw in [
                "repeated", "every", "rounds", "iterated", "ongoing", "long-term"
            ])
            if not has_iteration:
                errors.append(
                    "Timing marked 'repeated' but no iteration indicators detected. "
                    "Verify timing classification."
                )

        return errors

    def _validate_bargaining_requirements(self, context: "GameContext") -> List[str]:
        """Check bargaining game requirements."""
        errors = []
        scenario_lower = context.raw_scenario.lower()

        is_bargaining = any(kw in scenario_lower for kw in [
            "negotiate", "bargain", "split", "divide", "offer"
        ])

        if is_bargaining and not context.outside_options:
            # Bargaining without BATNA is ambiguous
            errors.append(
                "Bargaining scenario detected but no outside options specified. "
                "Consider adding BATNA (Best Alternative to Negotiated Agreement)."
            )

        return errors

    def _validate_ordinal_consistency(self, context: "GameContext") -> List[str]:
        """Check that inferred ordinal structure matches payoff values."""
        errors = []

        if hasattr(context, 'inferred_ordinal_structure') and context.inferred_ordinal_structure:
            # Check if payoff values preserve the ordinal ordering
            # This is a sanity check on Phase A to Phase B consistency
            ordinal = context.inferred_ordinal_structure

            # Extract actual payoff values and compare orderings
            # (Implementation depends on ordinal structure format)
            # TODO: Implement detailed ordinal consistency check
            pass

        return errors


# Singleton instance
game_theoretic_validator = GameTheoreticValidator()
```

**Why:** JSON schema validation ensures structure; this ensures game-theoretic semantics. Catching inconsistencies (e.g., "complete information" with "hidden values") early prevents downstream solver failures.

---

### 6.2 Integrate Validator into Parse

**File:** `backend/src/llm/service.py`

**Add to `parse_scenario`:**

```python
from .validators import game_theoretic_validator

async def parse_scenario(self, scenario: str) -> GameContext:
    # ... Phase A and Phase B ...

    # Validate game-theoretic consistency
    validation_errors = game_theoretic_validator.validate(context)

    if validation_errors:
        # Add as warnings, not hard failures
        for error in validation_errors:
            context.ambiguities.append({
                "type": "validation_warning",
                "message": error,
            })

    return context
```

**Why:** Warnings don't block analysis but surface potential issues to users and downstream components.

---

## Phase 7: Failure Explanation Layer

### 7.1 Create Failure Explanation Prompt

**File:** `backend/src/llm/prompts/failure_explain.py` (NEW FILE)

```python
"""
Failure Explanation Prompt

Purpose: Generate user-friendly explanations when solvers fail.
         Called post-solve, preserves determinism of solving.
"""

FAILURE_EXPLAIN_SYSTEM = """You are a game theory expert explaining why an analysis couldn't be completed.

Your task is to:
1. Explain the failure in simple, non-technical terms
2. Suggest what information might be missing
3. Offer concrete steps the user can take

Be helpful and constructive, not apologetic. Focus on actionable guidance.

Keep your explanation under 150 words.
"""

FAILURE_EXPLAIN_USER = """The game theory solver encountered an issue:

**Game Type:** {game_type}
**Error:** {error_message}
**Solver:** {solver_name}

**Original Scenario:**
{scenario}

**Parsed Context:**
- Players: {num_players}
- Actions: {actions_summary}
- Payoffs provided: {num_payoffs}
- Timing: {timing}

Explain why this failed and how the user can fix it."""


def build_failure_prompt(
    game_type: str,
    error_message: str,
    solver_name: str,
    scenario: str,
    context: "GameContext"
) -> dict:
    """Build failure explanation prompt."""
    return {
        "system": FAILURE_EXPLAIN_SYSTEM,
        "user": FAILURE_EXPLAIN_USER.format(
            game_type=game_type,
            error_message=error_message,
            solver_name=solver_name,
            scenario=scenario[:500],  # Truncate for token efficiency
            num_players=len(context.players),
            actions_summary=str(context.actions)[:200],
            num_payoffs=len(context.payoffs),
            timing=context.timing,
        ),
    }
```

**Why:** Technical solver errors ("Cannot build PayoffMatrix: missing values") are unhelpful to users. LLM translation makes failures actionable.

---

### 7.2 Add Failure Explanation Method

**File:** `backend/src/llm/service.py`

**Add method:**

```python
async def explain_failure(
    self,
    game_type: str,
    error_message: str,
    solver_name: str,
    context: GameContext,
) -> str:
    """
    Generate user-friendly explanation for solver failures.

    Called AFTER solve fails, not during. Preserves determinism.
    """
    prompt = build_failure_prompt(
        game_type=game_type,
        error_message=error_message,
        solver_name=solver_name,
        scenario=context.raw_scenario,
        context=context,
    )

    explanation = await self.provider.complete(
        system=prompt["system"],
        user=prompt["user"],
        enable_thinking=False,  # Direct explanation, no reasoning needed
        temperature=LLM_TEMPERATURES["failure_explain"],
        max_tokens=256,
    )

    return explanation
```

**Why:** Post-solve LLM call doesn't affect solver correctness. Users get actionable feedback without compromising determinism.

---

### 7.3 Integrate into Analyzer

**File:** `backend/src/core/analyzer.py`

**Modify solve step:**

```python
async def analyze(self, scenario: str) -> AnalysisResult:
    # ... parse, classify ...

    # Solve
    try:
        solution = self.solver_factory.solve(context, game_type)
    except SolverError as e:
        # Generate user-friendly explanation
        failure_explanation = await self.llm_service.explain_failure(
            game_type=game_type.value,
            error_message=str(e),
            solver_name=e.solver_name if hasattr(e, 'solver_name') else "unknown",
            context=context,
        )

        return AnalysisResult(
            success=False,
            error_message=failure_explanation,
            original_error=str(e),  # Keep technical error for logging
            # ... other fields ...
        )

    # ... verify, explain ...
```

**Why:** Users see helpful guidance instead of stack traces.

---

## Phase 8: Repeated Game Strategy Detection

### 8.1 Create Strategy Pattern Detector

**File:** `backend/src/llm/prompts/repeated_strategy.py` (NEW FILE)

```python
"""
Repeated Game Strategy Detection

Purpose: Identify strategy patterns (TFT, Grim Trigger, etc.) in repeated games.
         Runs as sub-phase when timing="repeated" detected.
"""

STRATEGY_DETECT_SYSTEM = """You are analyzing a repeated game scenario for strategy patterns.

Identify which strategy type best matches the described behavior:

1. **Tit-for-Tat (TFT):** Start cooperative, then copy opponent's last move
   - Keywords: "match", "reciprocate", "do what they did", "respond in kind"

2. **Grim Trigger:** Cooperate until defection, then defect forever
   - Keywords: "never forgive", "permanent punishment", "one strike"

3. **Forgiving Tit-for-Tat:** Like TFT but forgives occasional defections
   - Keywords: "forgive", "give another chance", "mostly cooperate"

4. **Always Defect:** Never cooperate
   - Keywords: "always compete", "never trust", "maximize short-term"

5. **Always Cooperate:** Always cooperate regardless
   - Keywords: "always trust", "unconditional cooperation"

6. **Trigger with Threshold:** Cooperate unless defection rate exceeds threshold
   - Keywords: "tolerate some", "pattern of defection", "repeated cheating"

OUTPUT FORMAT (JSON):
{
  "detected_strategy": "tit_for_tat" | "grim_trigger" | "forgiving_tft" | "always_defect" | "always_cooperate" | "trigger_threshold" | "unknown",
  "confidence": 0.0-1.0,
  "evidence": ["keyword1", "phrase1", ...],
  "discount_factor_hint": null | 0.0-1.0  // If time preference mentioned
}
"""

STRATEGY_DETECT_USER = """Analyze this repeated game scenario for strategy patterns:

{scenario}

Identified as repeated game with stage game structure:
{stage_game_summary}

Detect the strategy pattern:"""


def build_strategy_detect_prompt(scenario: str, stage_game_summary: str) -> dict:
    """Build strategy detection prompt for repeated games."""
    return {
        "system": STRATEGY_DETECT_SYSTEM,
        "user": STRATEGY_DETECT_USER.format(
            scenario=scenario,
            stage_game_summary=stage_game_summary,
        ),
        "enable_thinking": True,  # Reasoning helps identify patterns
    }
```

**Why:** Repeated games require understanding the strategy pattern (TFT, Grim Trigger, etc.) to solve correctly. This sub-phase extracts that structure explicitly.

---

### 8.2 Integrate Strategy Detection

**File:** `backend/src/llm/service.py`

**Add method:**

```python
async def detect_repeated_strategy(
    self,
    scenario: str,
    stage_game: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Detect strategy pattern in repeated games.

    Returns:
        {
            "detected_strategy": str,
            "confidence": float,
            "evidence": List[str],
            "discount_factor_hint": Optional[float],
        }
    """
    stage_summary = self._summarize_stage_game(stage_game)

    prompt = build_strategy_detect_prompt(scenario, stage_summary)

    result = await self.provider.complete_json(
        system=prompt["system"],
        user=prompt["user"],
        schema=STRATEGY_DETECT_SCHEMA,
        enable_thinking=True,
        temperature=0.3,
        max_tokens=256,
    )

    return result

def _summarize_stage_game(self, stage_game: Dict[str, Any]) -> str:
    """Create text summary of stage game for strategy detection."""
    return (
        f"Players: {stage_game.get('players', 'unknown')}\n"
        f"Actions: {stage_game.get('actions', 'unknown')}\n"
        f"Payoff structure: {stage_game.get('structure', 'unknown')}"
    )
```

---

### 8.3 Call from Parse for Repeated Games

**File:** `backend/src/llm/service.py`

**Modify `parse_scenario`:**

```python
async def parse_scenario(self, scenario: str) -> GameContext:
    # ... Phase A, Phase B ...

    # Phase A.3: Strategy pattern detection for repeated games
    if context.timing == "repeated":
        strategy_info = await self.detect_repeated_strategy(
            scenario=scenario,
            stage_game={
                "players": [p["label"] for p in context.players],
                "actions": context.actions,
                "structure": context.inferred_ordinal_structure,
            },
        )

        context.repeated_strategy = strategy_info["detected_strategy"]
        context.discount_factor = strategy_info.get("discount_factor_hint")

        if strategy_info["confidence"] < 0.6:
            context.ambiguities.append({
                "type": "uncertain_strategy",
                "message": f"Repeated game strategy unclear. "
                          f"Detected '{strategy_info['detected_strategy']}' "
                          f"with {strategy_info['confidence']:.0%} confidence.",
            })

    return context
```

**Why:** Repeated games are fundamentally different from one-shot games. The strategy pattern (TFT vs Grim Trigger) determines the equilibrium. Explicit detection prevents misclassification.

---

## Phase 9: Negative Discriminators for Classification Rules

### 9.1 Update Divide Dollar Rule

**File:** `backend/src/game_theory/rules.py`

**Modify `rule_divide_dollar_pattern`:**

```python
def rule_divide_dollar_pattern(
    context: GameContext,
    scenario: str
) -> Optional[ClassificationResult]:
    """
    Detect divide-the-dollar games.

    POSITIVE: Fixed sum splitting, simultaneous demands
    NEGATIVE: BATNA present -> Nash Bargaining instead
    """
    scenario_lower = scenario.lower()

    # === NEGATIVE DISCRIMINATORS (check first) ===

    # If outside options/BATNA mentioned, it's Nash Bargaining
    if context.outside_options:
        return None

    batna_indicators = [
        "walk away", "alternative", "outside option",
        "reservation price", "best alternative", "batna",
        "if no deal", "disagreement point"
    ]
    if any(ind in scenario_lower for ind in batna_indicators):
        return None

    # If sequential offers, it's Alternating Offers
    sequential_indicators = [
        "counter-offer", "back and forth", "respond to offer",
        "rubinstein", "alternating"
    ]
    if any(ind in scenario_lower for ind in sequential_indicators):
        return None

    # === POSITIVE PATTERNS ===

    divide_patterns = [
        r"split\s+\$?\d+",
        r"divide\s+(the\s+)?\$?\d+",
        r"each\s+(propose|claim|demand)",
        r"both\s+(propose|claim|demand)",
        r"if\s+claims\s+exceed",
        r"neither\s+gets\s+anything",
        r"fixed\s+(amount|sum|pot)",
    ]

    # ... rest of existing logic ...
```

**Why:** Divide Dollar vs Nash Bargaining is a common confusion. BATNA presence definitively distinguishes them. Checking negatives first prevents false positives.

---

### 9.2 Update All-Pay Rule

**File:** `backend/src/game_theory/rules.py`

**Modify `rule_all_pay_from_scenario`:**

```python
def rule_all_pay_from_scenario(
    context: GameContext,
    scenario: str
) -> Optional[ClassificationResult]:
    """
    Detect all-pay auctions without explicit "auction" keyword.

    POSITIVE: Single winner, all pay costs (contests, R&D races)
    NEGATIVE: PD structure (mutual outcomes, strategic interdependence)
    """
    scenario_lower = scenario.lower()

    # === NEGATIVE DISCRIMINATORS (check first) ===

    # PD structure: outcomes depend on both players' choices
    pd_structure_indicators = [
        "both cooperate", "both defect", "mutual",
        "if they each", "each player's outcome depends on the other",
        "cooperate or defect", "cooperate/defect",
        "betray", "stay silent", "confess"
    ]
    if any(ind in scenario_lower for ind in pd_structure_indicators):
        return None

    # Standard auction without "all pay" aspect
    standard_auction = [
        "highest bidder wins", "winner pays bid",
        "second-price", "vickrey", "sealed bid"
    ]
    if any(ind in scenario_lower for ind in standard_auction):
        # Check if "all pay" aspect is mentioned
        all_pay_aspect = [
            "all pay", "everyone pays", "losers pay",
            "costs are sunk", "lose their bid", "effort lost"
        ]
        if not any(asp in scenario_lower for asp in all_pay_aspect):
            return None

    # === POSITIVE PATTERNS ===

    all_pay_patterns = [
        "investments are lost", "effort is lost regardless",
        "only one wins", "single winner", "compete for single prize",
        "contest", "research grant", "lobbying",
        "sunk cost", "r&d race", "patent race",
        "war of attrition", "all-pay"
    ]

    # ... rest of existing logic ...
```

**Why:** "Research Grant Contest" was misclassified as PD because both involve competition. The key difference: All-Pay has a single winner with sunk costs; PD has mutual outcomes. Negative discriminators encode this.

---

## Phase 10: Benchmark Suite

### 10.1 Create Stratified Test Scenarios

**File:** `tests/e2e_diagnostic/stratified_scenarios.py` (NEW FILE)

```python
"""
Game-Theoretic Stratified Benchmark Suite

Categories based on structural complexity, not just game type.
Each category tests specific parsing/classification challenges.
"""

STRATIFIED_SCENARIOS = {
    # Category 1: Structural Clarity
    # Clear 2-player, explicit numeric payoffs, obvious game type
    "structural_clarity": [
        {
            "name": "explicit_pd_matrix",
            "scenario": """
                Two firms choosing prices. Payoff matrix:
                - Both high price: (3, 3)
                - Both low price: (1, 1)
                - One high, one low: high gets 0, low gets 5
            """,
            "expected_type": "prisoners_dilemma",
            "expected_payoff_structure": "T > R > P > S",
            "difficulty": "easy",
        },
        {
            "name": "explicit_coordination",
            "scenario": """
                Two drivers at intersection. Each chooses Left or Right.
                If both go same direction: (2, 2)
                If different directions: crash (0, 0)
            """,
            "expected_type": "coordination",
            "expected_payoff_structure": "symmetric",
            "difficulty": "easy",
        },
        # ... 8-13 more scenarios ...
    ],

    # Category 2: Ordinal Payoffs
    # Qualitative language only, must infer ordinal structure
    "ordinal_payoffs": [
        {
            "name": "qualitative_chicken",
            "scenario": """
                Two companies in a price war. Neither wants to back down,
                but if both keep cutting prices, it's catastrophic for both.
                Better to lose face than go bankrupt together.
            """,
            "expected_type": "chicken",
            "expected_payoff_structure": "T > R > S > P",
            "difficulty": "medium",
        },
        {
            "name": "qualitative_stag_hunt",
            "scenario": """
                Two hunters can pursue a stag together (big reward if both commit)
                or each hunt rabbits alone (small but guaranteed).
                If one commits to stag while the other hunts rabbits,
                the stag hunter gets nothing.
            """,
            "expected_type": "stag_hunt",
            "expected_payoff_structure": "R > T > P > S",
            "difficulty": "medium",
        },
        # ... 8-13 more scenarios ...
    ],

    # Category 3: Mixed Timing
    # Scenarios with complex timing structure
    "mixed_timing": [
        {
            "name": "sequential_then_simultaneous",
            "scenario": """
                First, the incumbent chooses capacity (high or low).
                Then, seeing this, both incumbent and entrant
                simultaneously choose prices.
            """,
            "expected_type": "entry_deterrence",
            "expected_timing": "sequential",
            "difficulty": "hard",
        },
        # ... more scenarios ...
    ],

    # Category 4: Information Inference
    # Must detect incomplete/asymmetric information from context
    "information_inference": [
        {
            "name": "hidden_type",
            "scenario": """
                A job applicant can get an MBA (costly) to signal ability.
                Employers can't directly observe ability, only credentials.
                High-ability applicants find the MBA easier to complete.
            """,
            "expected_type": "job_market_signaling",
            "expected_information": "incomplete",
            "difficulty": "medium",
        },
        # ... more scenarios ...
    ],

    # Category 5: Multi-Equilibrium
    # Games with multiple equilibria (tests equilibrium enumeration)
    "multi_equilibrium": [
        {
            "name": "battle_of_sexes",
            "scenario": """
                A couple deciding between opera and football.
                Both prefer being together, but he prefers football,
                she prefers opera. Going alone is worst.
            """,
            "expected_type": "battle_of_the_sexes",
            "expected_equilibria_count": 3,  # 2 pure + 1 mixed
            "difficulty": "medium",
        },
        # ... more scenarios ...
    ],

    # Category 6: Cooperative Structure
    # Coalition, Shapley, voting games
    "cooperative_structure": [
        {
            "name": "three_player_coalition",
            "scenario": """
                Three companies can form coalitions.
                A alone: 10, B alone: 20, C alone: 30
                A+B: 40, A+C: 50, B+C: 60
                A+B+C: 100
            """,
            "expected_type": "coalition_game",
            "expected_solution": "shapley_value",
            "difficulty": "medium",
        },
        # ... more scenarios ...
    ],
}


def get_scenarios_by_category(category: str) -> list:
    """Get all scenarios for a category."""
    return STRATIFIED_SCENARIOS.get(category, [])


def get_all_scenarios() -> list:
    """Get all scenarios across all categories."""
    all_scenarios = []
    for category, scenarios in STRATIFIED_SCENARIOS.items():
        for scenario in scenarios:
            scenario["category"] = category
            all_scenarios.append(scenario)
    return all_scenarios
```

**Why:** Stratified testing identifies specific weaknesses. "50% accuracy on ordinal payoffs, 90% on explicit payoffs" is more actionable than "70% overall accuracy."

---

### 10.2 Create Benchmark Runner

**File:** `tests/e2e_diagnostic/benchmark_runner.py` (NEW FILE)

```python
"""
Stratified Benchmark Runner

Runs all scenarios, computes per-category metrics.
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, List, Any

from .stratified_scenarios import get_all_scenarios, STRATIFIED_SCENARIOS


class BenchmarkRunner:
    """Run stratified benchmarks and collect metrics."""

    def __init__(self, analyzer):
        self.analyzer = analyzer
        self.results = []

    async def run_all(self) -> Dict[str, Any]:
        """Run all scenarios and return results."""
        scenarios = get_all_scenarios()

        for scenario in scenarios:
            result = await self._run_single(scenario)
            self.results.append(result)

        return self._compute_metrics()

    async def run_category(self, category: str) -> Dict[str, Any]:
        """Run scenarios for a single category."""
        scenarios = STRATIFIED_SCENARIOS.get(category, [])

        for scenario in scenarios:
            scenario["category"] = category
            result = await self._run_single(scenario)
            self.results.append(result)

        return self._compute_metrics()

    async def _run_single(self, scenario: Dict[str, Any]) -> Dict[str, Any]:
        """Run a single scenario and compare to expected."""
        start_time = datetime.now()

        try:
            analysis = await self.analyzer.analyze(scenario["scenario"])

            result = {
                "name": scenario["name"],
                "category": scenario["category"],
                "difficulty": scenario["difficulty"],
                "success": True,
                "classification_correct": (
                    analysis.classification.game_type.value == scenario["expected_type"]
                ),
                "actual_type": analysis.classification.game_type.value,
                "expected_type": scenario["expected_type"],
                "confidence": analysis.classification.confidence,
                "latency_ms": (datetime.now() - start_time).total_seconds() * 1000,
            }

            # Check payoff structure if expected
            if "expected_payoff_structure" in scenario:
                result["payoff_structure_correct"] = self._check_payoff_structure(
                    analysis.game_context,
                    scenario["expected_payoff_structure"]
                )

            # Check information if expected
            if "expected_information" in scenario:
                result["information_correct"] = (
                    analysis.game_context.information == scenario["expected_information"]
                )

        except Exception as e:
            result = {
                "name": scenario["name"],
                "category": scenario["category"],
                "difficulty": scenario["difficulty"],
                "success": False,
                "error": str(e),
                "latency_ms": (datetime.now() - start_time).total_seconds() * 1000,
            }

        return result

    def _compute_metrics(self) -> Dict[str, Any]:
        """Compute aggregate metrics from results."""
        metrics = {
            "total": len(self.results),
            "successful": sum(1 for r in self.results if r["success"]),
            "classification_accuracy": self._accuracy("classification_correct"),
            "by_category": {},
            "by_difficulty": {},
            "average_latency_ms": sum(r["latency_ms"] for r in self.results) / len(self.results),
            "confusion_matrix": self._build_confusion_matrix(),
        }

        # Per-category metrics
        for category in STRATIFIED_SCENARIOS.keys():
            cat_results = [r for r in self.results if r["category"] == category]
            if cat_results:
                metrics["by_category"][category] = {
                    "total": len(cat_results),
                    "accuracy": self._accuracy("classification_correct", cat_results),
                    "avg_latency_ms": sum(r["latency_ms"] for r in cat_results) / len(cat_results),
                }

        # Per-difficulty metrics
        for difficulty in ["easy", "medium", "hard"]:
            diff_results = [r for r in self.results if r.get("difficulty") == difficulty]
            if diff_results:
                metrics["by_difficulty"][difficulty] = {
                    "total": len(diff_results),
                    "accuracy": self._accuracy("classification_correct", diff_results),
                }

        return metrics

    def _accuracy(self, field: str, results: List[Dict] = None) -> float:
        """Compute accuracy for a boolean field."""
        results = results or self.results
        correct = sum(1 for r in results if r.get(field, False))
        return correct / len(results) if results else 0.0

    def _build_confusion_matrix(self) -> Dict[str, Dict[str, int]]:
        """Build confusion matrix: expected -> actual -> count."""
        matrix = {}
        for r in self.results:
            if r["success"] and "expected_type" in r and "actual_type" in r:
                expected = r["expected_type"]
                actual = r["actual_type"]
                if expected not in matrix:
                    matrix[expected] = {}
                matrix[expected][actual] = matrix[expected].get(actual, 0) + 1
        return matrix
```

**Why:** Structured benchmark runner enables automated regression testing and identifies category-specific weaknesses for targeted improvement.

---

## Implementation Order

Execute phases in this order to minimize risk and maximize testability:

| Order | Phase | Estimated Effort | Dependencies | Verification |
|-------|-------|------------------|--------------|--------------|
| 1 | Model Configuration (1.1-1.2) | 30 min | None | Config loads correctly |
| 2 | Token Budgets and Temperatures (3.2, 4.1) | 30 min | None | Config loads correctly |
| 3 | Complexity Estimator (3.1) | 1 hour | None | Unit test with sample scenarios |
| 4 | Phase A Prompt (2.2) | 1 hour | None | Manual test with 3 scenarios |
| 5 | Phase B Prompt (2.3) | 1 hour | Phase A | Manual test with 3 scenarios |
| 6 | Two-Phase Parse Integration (2.4) | 2 hours | Phases 1-5 | E2E test suite |
| 7 | Domain Validator (6.1-6.2) | 1.5 hours | Phase 6 | Unit tests + E2E |
| 8 | Confidence Calibration (5.1-5.2) | 1 hour | None | Classification tests |
| 9 | Negative Discriminators (9.1-9.2) | 1 hour | None | Classification tests |
| 10 | Failure Explanation (7.1-7.3) | 1.5 hours | Phase 6 | Manual failure tests |
| 11 | Repeated Strategy Detection (8.1-8.3) | 2 hours | Phase 6 | Repeated game tests |
| 12 | Benchmark Suite (10.1-10.2) | 3 hours | All above | Full benchmark run |

**Total estimated effort:** ~15 hours

---

## Verification Checkpoints

After each major phase, verify:

### After Phase 2 (Two-Phase Parse)
```bash
# Run parsing tests
python -m pytest backend/tests/test_llm_service.py -v -k "parse"

# Manual verification: check thinking tags appear in Phase A, not Phase B
python -c "
from backend.src.llm.service import LLMService
import asyncio
svc = LLMService()
result = asyncio.run(svc.parse_scenario('Two firms choosing prices...'))
print(result)
"
```

### After Phase 5 (Confidence Calibration)
```bash
# Run classification tests
python -m tests.e2e_diagnostic.run --all --no-stress

# Verify PD/Chicken/Stag Hunt disambiguation triggers more often
```

### After Phase 9 (Negative Discriminators)
```bash
# Specifically test the previously failing scenarios
python -m tests.e2e_diagnostic.run --scenario divide_dollar
python -m tests.e2e_diagnostic.run --scenario all_pay
```

### After Phase 12 (Benchmark Suite)
```bash
# Full stratified benchmark
python -m tests.e2e_diagnostic.benchmark --all --output results.json

# Review per-category accuracy
cat results.json | jq '.by_category'
```

---

## Rollback Plan

If issues arise after deployment:

1. **Model regression:** Revert `config.py` to use 4B as primary
2. **Two-phase parse failures:** Add `USE_LEGACY_PARSE=true` env flag to bypass two-phase
3. **Confidence calibration issues:** Set all thresholds to 0.6 (original default)

Each phase is designed to be independently revertible.

---

## Success Criteria

| Metric | Current | Target | Measurement |
|--------|---------|--------|-------------|
| Classification accuracy | 95%* | 97%+ | Stratified benchmark |
| Ordinal payoff accuracy | Unknown | 90%+ | Ordinal category tests |
| Average parse latency | ~2s | <3s | Benchmark timing |
| JSON parse failure rate | ~5% | <1% | Phase B extraction errors |
| User-reported confusion | N/A | Decrease | Feedback tracking |

*After Round 2 fixes

---

## Files to Create

| File | Purpose |
|------|---------|
| `backend/src/llm/prompts/parse_phase_a.py` | Phase A understanding prompt |
| `backend/src/llm/prompts/parse_phase_b.py` | Phase B extraction prompt |
| `backend/src/llm/prompts/failure_explain.py` | Solver failure explanation |
| `backend/src/llm/prompts/repeated_strategy.py` | Repeated game strategy detection |
| `backend/src/llm/validators.py` | Game-theoretic validation |
| `tests/e2e_diagnostic/stratified_scenarios.py` | Stratified benchmark scenarios |
| `tests/e2e_diagnostic/benchmark_runner.py` | Benchmark runner |

## Files to Modify

| File | Changes |
|------|---------|
| `backend/src/llm/config.py` | Model swap, thinking mode, temperatures, token budgets |
| `backend/src/llm/service.py` | Two-phase parse, complexity estimator, failure explanation |
| `backend/src/game_theory/rules.py` | Confidence calibration, negative discriminators |
| `backend/src/core/analyzer.py` | Failure explanation integration |

---

## Notes

- All LLM changes preserve the core principle: LLM for language, code for math
- Solvers and verifiers remain untouched and deterministic
- Two-phase parsing adds latency (~1s) but improves accuracy significantly
- Thinking mode token overhead is offset by better first-pass accuracy (fewer retries)
- Negative discriminators are conservative: better to fall through to correct rule than match incorrectly
