---
name: E2E LLM Diagnostic Evaluation & Stress Testing
overview: Use LLM as a diagnostic critic to evaluate each pipeline component's quality, identify input requirements for accurate classification, assess context understanding, and stress test the system. Goal is actionable improvements to each component, not replacement.
todos: []
isProject: false
---

# E2E LLM Diagnostic Evaluation & Component Improvement Plan

## 1. Philosophy: LLM as Critic, Not Replacement

Instead of replacing deterministic components with LLM (which would degrade accuracy), we use LLM as an **intelligent auditor** that:

- Evaluates input quality and identifies missing information
- Assesses whether classification has sufficient signal
- Critiques solution completeness and explanation clarity
- Generates adversarial test cases for stress testing
- Surfaces edge cases the deterministic rules don't handle well

The deterministic components remain the source of truth for computation; the LLM helps us understand *where they struggle* and *what inputs they need*.

---

## 2. Evaluation Phases Overview

```mermaid
flowchart TD
    subgraph Phase1 [Phase 1: Component Diagnostics]
        D1[Input Quality Audit]
        D2[Classification Signal Analysis]
        D3[Context Completeness Check]
        D4[Solution Clarity Audit]
        D5[Explanation Quality Score]
    end

    subgraph Phase2 [Phase 2: E2E Scenario Testing]
        E1[Matrix Games]
        E2[Bargaining Games]
        E3[Cooperative Games]
        E4[Auction Games]
        E5[Extensive Form Games]
    end

    subgraph Phase3 [Phase 3: Stress Testing]
        S1[Ambiguous Inputs]
        S2[Incomplete Information]
        S3[Edge Case Games]
        S4[Malformed Inputs]
        S5[Multi-Type Scenarios]
        S6[Load Testing]
    end

    subgraph Phase4 [Phase 4: Improvement Implementation]
        I1[Input Preprocessing]
        I2[Classification Rules]
        I3[Explanation Templates]
        I4[Error Messages]
    end

    Phase1 --> Phase2 --> Phase3 --> Phase4
```



---

## 3. Phase 1: Component Diagnostic Audits

For each pipeline component, create an LLM-based diagnostic that evaluates quality and identifies gaps.

### 3.1 Input Quality Auditor

**Purpose**: Analyze raw user input to determine if it contains sufficient information for accurate game theory analysis.

**LLM Prompt Structure**:

```
You are a game theory input quality auditor. Analyze the following scenario and evaluate:

1. PLAYERS: Are all players clearly identified? Are there implicit players?
2. ACTIONS/STRATEGIES: Are available choices explicitly stated or must be inferred?
3. PAYOFFS: Are payoffs/utilities explicit, relative, or missing entirely?
4. TIMING: Is the game simultaneous, sequential, or ambiguous?
5. INFORMATION: Is it complete/incomplete information? Stated or implied?
6. CONSTRAINTS: Are there stated constraints (budgets, BATNAs, reservation values)?
7. CONTEXT: Is there domain context that affects interpretation?

For each dimension, rate: EXPLICIT (clearly stated), IMPLICIT (can be inferred), MISSING (not determinable), AMBIGUOUS (multiple interpretations).

Output JSON:
{
  "overall_quality_score": 0-100,
  "dimensions": {
    "players": {"status": "...", "found": "...", "missing": "...", "suggestion": "..."},
    "strategies": {"status": "...", ...},
    "payoffs": {"status": "...", ...},
    "timing": {"status": "...", ...},
    "information": {"status": "...", ...},
    "constraints": {"status": "...", ...},
    "context": {"status": "...", ...}
  },
  "minimum_viable": true/false,
  "recommended_clarifications": ["...", "..."],
  "inferred_assumptions": ["...", "..."]
}
```

**Diagnostic Questions Answered**:

- What's the minimum information needed for each game type?
- Where do users typically under-specify?
- What assumptions does the system make that should be explicit?

### 3.2 Classification Signal Analyzer

**Purpose**: Evaluate whether the parsed context provides sufficient signal for confident classification.

**LLM Prompt Structure**:

```
You are a game theory classification analyst. Given the parsed GameContext, evaluate classification confidence:

PARSED CONTEXT:
{context_json}

CLASSIFICATION RULES (from rules.py):
{serialized_rules_with_priorities}

Analyze:
1. Which rules could potentially match? List with confidence.
2. Are there conflicting signals (e.g., both matrix and extensive form indicators)?
3. What additional information would disambiguate?
4. Is this a hybrid/multi-stage game that spans categories?
5. What's the risk of misclassification?

Output JSON:
{
  "primary_match": {"rule": "...", "confidence": 0.0-1.0, "evidence": ["..."]},
  "secondary_matches": [{"rule": "...", "confidence": 0.0-1.0, "evidence": ["..."]}],
  "conflicting_signals": ["..."],
  "disambiguation_questions": ["..."],
  "hybrid_indicators": ["..."],
  "misclassification_risk": "low|medium|high",
  "risk_explanation": "..."
}
```

**Diagnostic Questions Answered**:

- Which game types are hardest to distinguish?
- What keywords/structures are most predictive?
- Where should rules.py thresholds be adjusted?

### 3.3 Context Completeness Checker

**Purpose**: After parsing, verify all fields needed for the classified game type are populated.

**Requirements by Game Type** (reference for prompt):


| Game Type           | Required Fields                             | Optional but Valuable         |
| ------------------- | ------------------------------------------- | ----------------------------- |
| matrix_game         | players[], strategies[][], payoffs[][]      | is_symmetric, is_zero_sum     |
| prisoners_dilemma   | players[2], payoffs with T>R>P>S structure  | cooperation_labels            |
| nash_bargaining     | players[2], batna[], surplus or total_value | bargaining_weights            |
| cooperative_game    | players[], coalition_values{}               | characteristic_function       |
| first_price_auction | bidders[], valuations[]                     | reserve_price, bid_increments |
| extensive_form      | players[], game_tree or decision_nodes      | information_sets              |


**LLM evaluates**: Which required fields are missing/malformed? What defaults were assumed?

### 3.4 Solution Clarity Auditor

**Purpose**: Evaluate whether the solver output is complete and interpretable.

**LLM Prompt Structure**:

```
You are evaluating a game theory solution for clarity and completeness.

GAME TYPE: {game_type}
SOLUTION: {solution_json}

Evaluate:
1. Is the recommended strategy clearly actionable?
2. Are all equilibrium values present and labeled?
3. Is the solution unique, or are there multiple equilibria (stated)?
4. Are edge cases handled (e.g., no pure strategy equilibrium)?
5. Would a non-expert understand what to do?

Output JSON:
{
  "clarity_score": 0-100,
  "actionability": "clear|ambiguous|missing",
  "completeness": {"missing_fields": [], "extra_context_needed": []},
  "multiple_equilibria_handled": true/false,
  "edge_cases": {"detected": [], "handled": []},
  "improvement_suggestions": ["..."]
}
```

### 3.5 Explanation Quality Scorer

**Purpose**: Evaluate the LLM-generated explanation for accuracy, clarity, and actionability.

**Criteria**:

- **Accuracy**: Does the explanation match the solution?
- **Completeness**: Are key strategic insights covered?
- **Clarity**: Is jargon explained? Is it accessible?
- **Actionability**: Does the user know what to do?
- **Assumptions surfaced**: Are implicit assumptions made explicit?

**Output**: Quality scores per criterion + specific improvement suggestions.

---

## 4. Phase 2: E2E Scenario Testing (One-by-One)

Test each scenario through the full pipeline, collecting diagnostic data at every stage.

### 4.1 Test Scenario Categories

#### Category A: Matrix Games (5 scenarios)


| ID  | Scenario                                         | Expected Type     | Key Test Focus               |
| --- | ------------------------------------------------ | ----------------- | ---------------------------- |
| M1  | Classic Prisoner's Dilemma (explicit payoffs)    | prisoners_dilemma | Baseline accuracy            |
| M2  | Prisoner's Dilemma (narrative, implicit payoffs) | prisoners_dilemma | Payoff inference             |
| M3  | Coordination Game (two equilibria)               | coordination_game | Multiple equilibria handling |
| M4  | Zero-sum Game (competitive)                      | zero_sum_game     | Zero-sum detection           |
| M5  | Battle of Sexes (asymmetric preferences)         | battle_of_sexes   | Preference extraction        |


#### Category B: Bargaining Games (4 scenarios)


| ID  | Scenario                                | Expected Type   | Key Test Focus                      |
| --- | --------------------------------------- | --------------- | ----------------------------------- |
| B1  | Salary negotiation (explicit BATNAs)    | nash_bargaining | Standard bargaining                 |
| B2  | Business partnership (implicit surplus) | nash_bargaining | Surplus inference                   |
| B3  | Multi-issue negotiation                 | nash_bargaining | Complex trade-offs                  |
| B4  | Ultimatum framing                       | ultimatum_game  | Ultimatum vs bargaining distinction |


#### Category C: Cooperative Games (4 scenarios)


| ID  | Scenario                           | Expected Type    | Key Test Focus        |
| --- | ---------------------------------- | ---------------- | --------------------- |
| C1  | Cost sharing (explicit coalitions) | cooperative_game | Shapley calculation   |
| C2  | Voting power analysis              | voting_game      | Voting game detection |
| C3  | Airport cost allocation            | cost_allocation  | Real-world framing    |
| C4  | Joint venture (3+ players)         | cooperative_game | Coalition complexity  |


#### Category D: Auction Games (4 scenarios)


| ID  | Scenario               | Expected Type        | Key Test Focus           |
| --- | ---------------------- | -------------------- | ------------------------ |
| A1  | First-price sealed bid | first_price_auction  | Standard auction         |
| A2  | Second-price (Vickrey) | second_price_auction | Auction type distinction |
| A3  | Common value auction   | common_value_auction | Information asymmetry    |
| A4  | Multi-unit auction     | multi_unit_auction   | Complex auction handling |


#### Category E: Extensive Form Games (3 scenarios)


| ID  | Scenario                | Expected Type  | Key Test Focus           |
| --- | ----------------------- | -------------- | ------------------------ |
| E1  | Sequential market entry | extensive_form | Tree structure inference |
| E2  | Signaling game          | signaling_game | Information set handling |
| E3  | Repeated game (finite)  | repeated_game  | Stage game detection     |


### 4.2 Per-Scenario Test Protocol

For each scenario, execute:

```python
class ScenarioTestResult:
    scenario_id: str
    scenario_text: str
    expected_game_type: str

    # Stage 1: Input Quality
    input_audit: InputQualityAudit

    # Stage 2: Parse
    parse_result: GameContext
    parse_latency_ms: float
    parse_errors: list[str]

    # Stage 3: Classification
    classification_result: ClassificationResult
    classification_correct: bool
    classification_confidence: float
    classification_signal_analysis: SignalAnalysis

    # Stage 4: Solve
    solution_result: SolverResult
    solution_correct: bool  # vs ground truth
    solution_clarity_audit: ClarityAudit
    solve_latency_ms: float

    # Stage 5: Verify
    verification_result: VerificationResult
    verification_latency_ms: float

    # Stage 6: Explain
    explanation_result: ExplanationResult
    explanation_quality_score: ExplanationQuality
    explain_latency_ms: float

    # Stage 7: Visualize
    visualization_types: list[str]
    visualization_appropriate: bool

    # Aggregate
    total_latency_ms: float
    pipeline_success: bool
    improvement_recommendations: list[str]
```

### 4.3 Ground Truth Definition

For each scenario, define expected outcomes:

```yaml
scenario_id: M1
scenario_text: |
  Two suspects are arrested. If both stay silent, each gets 1 year.
  If one confesses and the other is silent, confessor goes free, silent gets 10 years.
  If both confess, each gets 5 years.
ground_truth:
  game_type: prisoners_dilemma
  players: ["Suspect 1", "Suspect 2"]
  strategies: [["Silent", "Confess"], ["Silent", "Confess"]]
  payoff_matrix:
    - [[-1, -1], [-10, 0]]
    - [[0, -10], [-5, -5]]
  nash_equilibrium: ["Confess", "Confess"]
  is_dominant_strategy: true
  pareto_optimal: ["Silent", "Silent"]
  key_insights:
    - "Individual rationality leads to collectively worse outcome"
    - "Both players have dominant strategy to confess"
```

---

## 5. Phase 3: Stress Testing

### 5.1 Ambiguous Input Tests

Test inputs where game type is genuinely unclear:


| ID   | Input Description                                     | Ambiguity Type      |
| ---- | ----------------------------------------------------- | ------------------- |
| AMB1 | Negotiation with auction fallback                     | Multi-type hybrid   |
| AMB2 | "Game" mentioned but no structure                     | Underspecified      |
| AMB3 | Competitive framing, cooperative solution             | Mixed signals       |
| AMB4 | Time pressure mentioned (sequential or simultaneous?) | Timing ambiguity    |
| AMB5 | Three players, pairwise interactions                  | Structure ambiguity |


**Expected behavior**: System should either:

- Request clarification (preferred)
- Make explicit assumptions and state them
- Classify with low confidence and explain alternatives

### 5.2 Incomplete Information Tests

Systematically remove information to find minimum viable inputs:

```python
def test_information_degradation(base_scenario, field_to_remove):
    """
    For each game type, identify minimum required information
    by progressively removing fields and testing classification/solve success.
    """
    degraded = remove_field(base_scenario, field_to_remove)
    result = run_pipeline(degraded)
    return {
        "field_removed": field_to_remove,
        "still_classifiable": result.classification_success,
        "still_solvable": result.solution_success,
        "assumptions_made": result.inferred_assumptions,
        "error_message_helpful": evaluate_error_clarity(result.error)
    }
```

**Fields to test removing**:

- Explicit payoff values
- Player names/count
- Strategy labels
- Timing indicators
- BATNA/reservation values
- Coalition specifications

### 5.3 Edge Case Games

Test mathematical and structural edge cases:


| ID    | Edge Case                             | Expected Challenge        |
| ----- | ------------------------------------- | ------------------------- |
| EDGE1 | 3+ player matrix game                 | Solver complexity         |
| EDGE2 | Asymmetric strategy counts (2x3, 3x4) | Matrix handling           |
| EDGE3 | Degenerate game (all payoffs equal)   | Multiple equilibria       |
| EDGE4 | No pure strategy equilibrium          | Mixed strategy required   |
| EDGE5 | Negative coalition values             | Shapley edge case         |
| EDGE6 | Zero surplus bargaining               | Trivial solution handling |
| EDGE7 | Single bidder auction                 | Degenerate auction        |
| EDGE8 | Infinite game (no explicit end)       | Boundary handling         |


### 5.4 Malformed Input Tests

Test system resilience to bad inputs:


| ID   | Malformation                        | Expected Behavior                |
| ---- | ----------------------------------- | -------------------------------- |
| MAL1 | Contradictory payoffs               | Detect and report                |
| MAL2 | Non-numeric payoffs ("high", "low") | Parse or request clarification   |
| MAL3 | Circular game tree                  | Detect invalid structure         |
| MAL4 | Negative probabilities              | Validation error                 |
| MAL5 | HTML/markdown in input              | Sanitize and parse               |
| MAL6 | Extremely long input (10K+ chars)   | Graceful handling                |
| MAL7 | Non-English input                   | Detect and respond appropriately |
| MAL8 | Injection attempts                  | Security validation              |


### 5.5 Multi-Type Scenario Tests

Real-world scenarios often combine game types:


| ID     | Scenario                          | Components               |
| ------ | --------------------------------- | ------------------------ |
| MULTI1 | Auction followed by negotiation   | auction → bargaining     |
| MULTI2 | Repeated prisoner's dilemma       | matrix × repeated        |
| MULTI3 | Coalition formation then division | cooperative × bargaining |
| MULTI4 | Sequential entry then competition | extensive → matrix       |


**Expected behavior**: Identify primary type, note secondary elements, or decompose into stages.

### 5.6 Load and Performance Testing

```python
stress_test_config = {
    "concurrent_requests": [1, 5, 10, 25, 50],
    "scenarios_per_batch": 20,  # Mix of all types
    "measure": [
        "p50_latency_ms",
        "p95_latency_ms",
        "p99_latency_ms",
        "error_rate",
        "throughput_rps",
        "memory_usage_mb",
        "gpu_utilization"  # For local LLM
    ],
    "duration_minutes": 5,
    "ramp_up_seconds": 30
}
```

---

## 6. Phase 4: Improvement Implementation

Based on diagnostic results, implement targeted improvements:

### 6.1 Input Preprocessing Enhancements

**Goal**: Improve parse success rate and reduce ambiguity.


| Finding                       | Improvement                          |
| ----------------------------- | ------------------------------------ |
| Users often omit payoff scale | Add payoff normalization prompt      |
| Implicit players not detected | Enhanced player extraction patterns  |
| Timing rarely explicit        | Add timing inference heuristics      |
| Domain jargon varies          | Expand domain-specific keyword lists |


**Implementation**:

```python
# backend/src/llm/prompts/parse_enhanced.py

PAYOFF_CLARIFICATION_PROMPT = """
The scenario mentions outcomes but not explicit payoffs.
Infer relative payoffs using this scale:
- Best outcome for player: 10
- Good outcome: 7
- Neutral: 5
- Bad outcome: 3
- Worst outcome: 1

State your inferred payoffs explicitly in the output.
"""

TIMING_INFERENCE_RULES = """
Infer timing from these signals:
- "simultaneously", "at the same time", "without knowing" → simultaneous
- "then", "after seeing", "in response to", "observes" → sequential
- "repeated", "over time", "each round" → repeated
If ambiguous, default to simultaneous and flag uncertainty.
"""
```

### 6.2 Classification Rule Improvements

**Goal**: Reduce misclassification and improve confidence calibration.


| Finding                                     | Improvement                                       |
| ------------------------------------------- | ------------------------------------------------- |
| prisoners_dilemma vs coordination confusion | Add payoff structure check (T>R>P>S)              |
| bargaining vs cooperative overlap           | Add "division" vs "coalition" keyword distinction |
| Low confidence not triggering LLM fallback  | Lower threshold from 0.6 to 0.5                   |
| Hybrid games mishandled                     | Add multi-type detection rule                     |


**Implementation**:

```python
# backend/src/game_theory/rules.py additions

class PrisonersDilemmaRule(ClassificationRule):
    def check_payoff_structure(self, context):
        """Verify T > R > P > S structure for true PD"""
        # T = temptation (defect while other cooperates)
        # R = reward (both cooperate)
        # P = punishment (both defect)
        # S = sucker (cooperate while other defects)
        ...

class HybridGameDetector(ClassificationRule):
    """Detect scenarios that span multiple game types"""
    priority = 5  # Run early

    def matches(self, context):
        type_signals = self.collect_type_signals(context)
        if len(type_signals) > 1:
            return ClassificationResult(
                game_type="hybrid",
                confidence=0.7,
                components=type_signals,
                recommendation="decompose_or_clarify"
            )
```

### 6.3 Explanation Template Improvements

**Goal**: More actionable, accurate explanations.


| Finding                       | Improvement                                |
| ----------------------------- | ------------------------------------------ |
| Jargon not explained          | Add glossary injection for technical terms |
| Action not clear              | Add explicit "What to do" section          |
| Assumptions buried            | Surface assumptions prominently            |
| Multiple equilibria confusing | Add equilibrium selection guidance         |


**Implementation**:

```python
# backend/src/llm/prompts/explain_enhanced.py

EXPLANATION_STRUCTURE = """
Structure your explanation as:

## Summary
[2-3 sentence overview accessible to non-experts]

## What This Means For You
[Direct, actionable guidance for each player]

## Key Assumptions Made
[Bullet list of assumptions, especially inferred ones]

## Strategic Insight
[Why this equilibrium? What drives the outcome?]

## If Assumptions Change
[How would different assumptions affect the recommendation?]
"""
```

### 6.4 Error Message Improvements

**Goal**: When pipeline fails, provide actionable feedback.


| Failure Mode    | Current Message                 | Improved Message                                                                                                                        |
| --------------- | ------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| Missing payoffs | "Could not parse payoffs"       | "I couldn't determine the payoffs. Please specify outcomes for each combination of choices, e.g., 'If both cooperate, each gains $100'" |
| Ambiguous type  | "Low confidence classification" | "This scenario has elements of both [X] and [Y]. Could you clarify: [specific question]?"                                               |
| Solver failure  | "Solver error"                  | "I couldn't find an equilibrium. This might be because [specific reason]. Try [specific fix]."                                          |


---

## 7. Test Harness Implementation

### 7.1 File Structure

```
backend/
├── tests/
│   └── e2e_diagnostic/
│       ├── __init__.py
│       ├── conftest.py              # Fixtures, scenario loader
│       ├── scenarios/
│       │   ├── matrix_games.yaml
│       │   ├── bargaining_games.yaml
│       │   ├── cooperative_games.yaml
│       │   ├── auction_games.yaml
│       │   ├── extensive_games.yaml
│       │   ├── stress_ambiguous.yaml
│       │   ├── stress_incomplete.yaml
│       │   ├── stress_edge_cases.yaml
│       │   └── stress_malformed.yaml
│       ├── auditors/
│       │   ├── input_quality.py
│       │   ├── classification_signal.py
│       │   ├── context_completeness.py
│       │   ├── solution_clarity.py
│       │   └── explanation_quality.py
│       ├── test_phase1_diagnostics.py
│       ├── test_phase2_scenarios.py
│       ├── test_phase3_stress.py
│       └── reporters/
│           ├── markdown_report.py
│           └── json_report.py
```

### 7.2 Test Execution

```bash
# Run all phases
pytest tests/e2e_diagnostic/ -v --tb=short --report=diagnostic_report.md

# Run specific phase
pytest tests/e2e_diagnostic/test_phase2_scenarios.py -v

# Run specific category
pytest tests/e2e_diagnostic/test_phase2_scenarios.py -k "matrix" -v

# Run stress tests with performance tracking
pytest tests/e2e_diagnostic/test_phase3_stress.py -v --benchmark-enable

# Generate detailed report
python -m tests.e2e_diagnostic.reporters.markdown_report --output reports/diagnostic_$(date +%Y%m%d).md
```

### 7.3 Report Format

```markdown
# E2E Diagnostic Evaluation Report
Generated: 2024-XX-XX

## Executive Summary
- Scenarios tested: 20
- Overall success rate: X%
- Classification accuracy: X%
- Average latency: Xms

## Phase 1: Component Health
| Component | Health Score | Key Issues |
|-----------|--------------|------------|
| Input Quality | 85% | Payoffs often implicit |
| Classification | 92% | bargaining/cooperative overlap |
| Solution | 98% | Edge cases in 3+ player |
| Explanation | 78% | Jargon not explained |

## Phase 2: Scenario Results
[Detailed per-scenario breakdown]

## Phase 3: Stress Test Results
[Ambiguous, incomplete, edge case, malformed results]

## Recommended Improvements
1. [Priority 1 improvement]
2. [Priority 2 improvement]
...

## Appendix: Raw Data
[Links to JSON results]
```

---

## 8. Success Metrics


| Metric                    | Current Baseline      | Target        | Measurement               |
| ------------------------- | --------------------- | ------------- | ------------------------- |
| Classification accuracy   | TBD (measure first)   | >95%          | Correct type / total      |
| Parse success rate        | TBD                   | >98%          | Successful parses / total |
| Solution correctness      | ~100% (deterministic) | 100%          | Match ground truth        |
| Explanation clarity score | TBD                   | >80/100       | LLM auditor score         |
| P95 latency               | TBD                   | <3000ms       | Performance test          |
| Stress test survival      | TBD                   | >90%          | Non-5xx responses         |
| Ambiguous input handling  | TBD                   | >80% graceful | Appropriate response      |


---

## 9. Timeline and Deliverables

### Week 1: Setup and Baseline

- Implement test harness structure
- Create scenario YAML files (20 scenarios)
- Implement LLM auditor prompts
- Run baseline measurements

### Week 2: Phase 1 & 2 Execution

- Run all component diagnostics
- Execute E2E scenario tests
- Document findings per component
- Identify top 5 improvement areas

### Week 3: Stress Testing

- Run ambiguous input tests
- Run incomplete information tests
- Run edge case tests
- Run load tests
- Document failure modes

### Week 4: Improvements and Validation

- Implement priority improvements
- Re-run tests to validate improvements
- Generate final report
- Document recommendations for future work

---

## 10. Risks and Mitigations


| Risk                                      | Impact | Mitigation                                                  |
| ----------------------------------------- | ------ | ----------------------------------------------------------- |
| LLM auditor gives inconsistent scores     | Medium | Use multiple runs, average scores, add calibration examples |
| Ground truth definitions subjective       | Medium | Have domain expert review scenario definitions              |
| Stress tests destabilize system           | Low    | Run in isolated environment, implement circuit breakers     |
| Improvements break existing functionality | High   | Comprehensive regression tests before/after                 |
| Scope creep into LLM replacement          | Medium | Strict adherence to "LLM as critic" philosophy              |


---

## 11. Future Considerations

After this evaluation, consider:

1. **Automated regression suite**: Run diagnostic tests on every PR
2. **User feedback loop**: Capture real user scenarios that fail
3. **Confidence calibration**: Tune classification thresholds based on data
4. **Cloud LLM evaluation**: Test same scenarios with cloud LLM for parse/explain quality comparison
5. **A/B testing**: Test explanation improvements with real users

