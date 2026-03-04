# Alternative Evaluation Plan: LLM-Driven Diagnostic Testing

## Overview

This evaluation plan focuses on **actionable insights** by testing each scenario individually through an LLM-as-auditor approach. Instead of batch testing, we systematically diagnose what's wrong with each component: input writing, classification accuracy, context understanding, and payoff/incentive modeling.

---

## Philosophy: Test One Thing at a Time

The existing evaluation plan is comprehensive but broad. This alternative:
1. **Tests one scenario at a time** with deep LLM analysis
2. **Identifies specific failure modes** rather than aggregate metrics
3. **Generates concrete improvement suggestions** per component
4. **Stress tests at boundaries** to find breaking points

---

## Phase 1: Single-Scenario E2E Diagnostic Pipeline

### 1.1 Scenario Selection Protocol

Test all 23 scenarios from `scenario-examples.ts` **one at a time**, plus:
- 5 custom edge-case scenarios
- 5 adversarial/malformed scenarios
- 5 real-world ambiguous scenarios

### 1.2 Per-Scenario LLM Audit Process

For **each scenario**, run through this diagnostic pipeline:

```
┌─────────────────────────────────────────────────────────────────┐
│                    SCENARIO: [Name]                             │
├─────────────────────────────────────────────────────────────────┤
│ Step 1: INPUT QUALITY AUDIT                                     │
│   └─ LLM evaluates: Is the input well-written?                 │
│                                                                 │
│ Step 2: CLASSIFICATION AUDIT                                    │
│   └─ LLM evaluates: Was the game type correctly identified?    │
│                                                                 │
│ Step 3: CONTEXT UNDERSTANDING AUDIT                             │
│   └─ LLM evaluates: Did the system understand the scenario?    │
│                                                                 │
│ Step 4: PAYOFF/INCENTIVE AUDIT                                  │
│   └─ LLM evaluates: Are payoffs, outcomes, incentives correct? │
│                                                                 │
│ Step 5: SOLUTION QUALITY AUDIT                                  │
│   └─ LLM evaluates: Is the solution actionable and correct?    │
│                                                                 │
│ Step 6: EXPLANATION CLARITY AUDIT                               │
│   └─ LLM evaluates: Is the explanation clear and accurate?     │
└─────────────────────────────────────────────────────────────────┘
```

---

## Phase 2: Input Quality Testing

### 2.1 What Makes a Good Input?

The LLM auditor evaluates each scenario input against these 10 dimensions:

| Dimension | Question | Score (1-5) |
|-----------|----------|-------------|
| **Player Clarity** | Are all players clearly identified with roles? | |
| **Action Explicitness** | Are available actions/choices clearly stated? | |
| **Payoff Completeness** | Are all payoffs/outcomes quantified or described? | |
| **Timing Signals** | Is the timing (simultaneous/sequential) clear? | |
| **Information Structure** | Is it clear what each player knows? | |
| **Incentive Alignment** | Are player incentives/motivations clear? | |
| **Constraint Specification** | Are limitations/rules explicitly stated? | |
| **Context Sufficiency** | Is there enough context to understand the situation? | |
| **Ambiguity Level** | Are there conflicting or unclear signals? | |
| **Natural Language Quality** | Is the writing clear and unambiguous? | |

### 2.2 Input Quality Audit Prompt

```python
INPUT_QUALITY_AUDIT_PROMPT = """
You are an expert input quality auditor for a game theory classification system.

SCENARIO INPUT:
{scenario_description}

TASK: Evaluate this input on 10 dimensions. For each, provide:
1. Score (1-5)
2. Specific issues found
3. Suggested improvement

## Evaluation Dimensions:

### 1. Player Clarity
- Are all players explicitly named?
- Are their roles/positions clear?
- Is the number of players unambiguous?

### 2. Action Explicitness
- Are available choices listed or implied?
- Are actions discrete or continuous?
- Are action constraints clear?

### 3. Payoff Completeness
- Are outcomes quantified (numbers) or qualitative (descriptions)?
- Are all outcome combinations covered?
- Are payoffs comparable across players?

### 4. Timing Signals
- Does the description indicate simultaneous or sequential moves?
- If sequential, is the move order clear?
- Are there timing keywords (e.g., "first", "then", "at the same time")?

### 5. Information Structure
- What does each player know when deciding?
- Are there private/hidden elements?
- Is there signaling or bluffing?

### 6. Incentive Alignment
- What does each player want?
- Are incentives cooperative, competitive, or mixed?
- Are outside options (BATNAs) mentioned?

### 7. Constraint Specification
- Are there rules limiting behavior?
- Are there enforcement mechanisms?
- Are there budget/resource limits?

### 8. Context Sufficiency
- Is there enough background to understand the situation?
- Are domain-specific terms explained?
- Is the stakes/importance clear?

### 9. Ambiguity Level
- Are there conflicting signals about game type?
- Could this scenario fit multiple game categories?
- Are there unresolved details?

### 10. Natural Language Quality
- Is the writing grammatically correct?
- Is it concise and clear?
- Does it avoid jargon?

OUTPUT FORMAT:
```json
{
  "overall_score": <1-50>,
  "dimensions": [
    {
      "name": "Player Clarity",
      "score": <1-5>,
      "issues": ["issue1", "issue2"],
      "improvement": "suggested fix"
    },
    ...
  ],
  "critical_issues": ["most important problems"],
  "rewritten_input": "improved version of the scenario"
}
```
"""
```

### 2.3 Actionable Insights from Input Audit

For each scenario, generate:
1. **Issue List**: What's missing or unclear?
2. **Improvement Suggestion**: How to rewrite the input
3. **Classification Risk**: How might poor input cause misclassification?

---

## Phase 3: Classification Accuracy Testing

### 3.1 Classification Audit Process

For each scenario:

```python
CLASSIFICATION_AUDIT_PROMPT = """
You are a game theory classification expert auditing a classification decision.

SCENARIO:
{scenario_description}

SYSTEM CLASSIFICATION:
- Primary Type: {classified_type}
- Confidence: {confidence}
- Alternatives: {alternatives}
- Reasoning: {reasoning}

GROUND TRUTH (if known):
- Expected Type: {expected_type}

TASK: Evaluate this classification decision.

## Audit Questions:

### 1. Correctness
- Is {classified_type} the correct game type?
- If not, what should it be?

### 2. Confidence Calibration
- Is {confidence}% confidence appropriate?
- Should it be higher or lower? Why?

### 3. Alternative Consideration
- Were appropriate alternatives considered?
- Any missed alternatives?

### 4. Rule Activation
- Which classification rules likely fired?
- Were any rules missing that should have applied?

### 5. Signal Analysis
- What signals in the input support {classified_type}?
- What signals contradict it?
- Are there conflicting signals?

### 6. Keyword Coverage
- What keywords were likely matched?
- Any important keywords missed?

### 7. Structural Features
- Does the scenario structure match {classified_type}?
- Player count appropriate?
- Action space appropriate?
- Timing appropriate?

### 8. Edge Case Detection
- Is this scenario a borderline case?
- Does it have hybrid characteristics?
- Could it legitimately be multiple types?

OUTPUT FORMAT:
```json
{
  "correctness": {
    "is_correct": true/false,
    "should_be": "correct type if different",
    "explanation": "why"
  },
  "confidence_calibration": {
    "current": <confidence>,
    "suggested": <new confidence>,
    "reason": "why adjust"
  },
  "signals": {
    "supporting": ["signal1", "signal2"],
    "contradicting": ["signal3"],
    "conflicting": ["signal4 vs signal5"]
  },
  "missed_rules": ["rules that should have fired"],
  "improvement_suggestions": ["how to improve classification"]
}
```
"""
```

### 3.2 Classification Error Categories

Track which errors occur most:

| Error Type | Description | Action |
|------------|-------------|--------|
| **Type Confusion** | PD classified as Stag Hunt | Improve payoff structure analysis |
| **Timing Misread** | Sequential as simultaneous | Add timing keyword rules |
| **Information Blindness** | Missing perfect/imperfect info | Add information structure rules |
| **Hybrid Failure** | Multi-type scenario mishandled | Add hybrid detection |
| **Keyword Overfit** | Wrong match on superficial keywords | Improve keyword weighting |
| **Structural Mismatch** | Player count/actions wrong | Validate structure before classify |

---

## Phase 4: Context Understanding Testing

### 4.1 Context Completeness Audit

```python
CONTEXT_UNDERSTANDING_AUDIT_PROMPT = """
You are auditing whether a game theory system correctly understood a scenario.

SCENARIO:
{scenario_description}

SYSTEM'S UNDERSTANDING (extracted context):
{extracted_context}

TASK: Evaluate context extraction completeness and accuracy.

## What Should Be Extracted:

### 1. Players
- Who are the players?
- What are their roles?
- What are their relationships?

### 2. Decisions
- What choices does each player face?
- When do they decide?
- Are decisions reversible?

### 3. Outcomes
- What outcomes are possible?
- How do outcomes depend on choices?
- Are outcomes certain or probabilistic?

### 4. Payoffs
- What does each player gain/lose?
- Are payoffs monetary or non-monetary?
- Are payoffs comparable across players?

### 5. Incentives
- What does each player want?
- Are they cooperating or competing?
- What are their outside options?

### 6. Information
- What does each player know?
- What is hidden?
- Is there learning/signaling?

### 7. Constraints
- What rules govern the interaction?
- Are there commitments/enforcement?
- Are there time/budget limits?

### 8. Background
- What is the broader context?
- What is at stake?
- What are social/cultural factors?

OUTPUT FORMAT:
```json
{
  "extraction_accuracy": <0-100>,
  "missing_elements": [
    {"element": "name", "importance": "high/medium/low", "impact": "how it affects analysis"}
  ],
  "misunderstood_elements": [
    {"element": "name", "extracted": "what system got", "actual": "what it should be"}
  ],
  "context_sufficiency": {
    "for_classification": true/false,
    "for_solving": true/false,
    "for_explanation": true/false
  },
  "recommendations": ["what to extract better"]
}
```
"""
```

---

## Phase 5: Payoff, Outcome, and Incentive Testing

### 5.1 Payoff Structure Audit

This is **critical** for correct classification and solving.

```python
PAYOFF_AUDIT_PROMPT = """
You are auditing payoff structure extraction and analysis.

SCENARIO:
{scenario_description}

EXTRACTED PAYOFFS:
{payoff_matrix_or_structure}

TASK: Evaluate payoff extraction accuracy and completeness.

## Audit Dimensions:

### 1. Payoff Identification
- Were all payoffs correctly identified?
- Are payoffs numeric or need conversion?
- Are units consistent?

### 2. Player Assignment
- Are payoffs correctly assigned to players?
- Is the payoff ordering correct (row player, column player)?

### 3. Outcome Coverage
- Are all strategy combinations covered?
- Any missing outcomes?

### 4. Payoff Relationships
- Is T > R > P > S structure correct (for PD-like games)?
- Is R > T pattern correct (for coordination games)?
- Are asymmetries captured?

### 5. BATNA/Outside Options
- Are reservation values identified?
- Are outside options correctly modeled?

### 6. Incentive Analysis
- Do extracted payoffs match described incentives?
- Are dominant strategies correctly implied?
- Is equilibrium analysis supported?

### 7. Scale and Normalization
- Are payoffs on comparable scales?
- Should normalization be applied?

### 8. Missing Information
- What payoff info is missing from input?
- Were reasonable assumptions made?
- Are assumptions stated?

OUTPUT FORMAT:
```json
{
  "payoff_accuracy": <0-100>,
  "extraction_issues": [
    {"issue": "description", "severity": "high/medium/low", "fix": "how to fix"}
  ],
  "structure_analysis": {
    "game_type_implied": "what payoff structure suggests",
    "matches_classification": true/false,
    "relationship_pattern": "T>R>P>S or other"
  },
  "incentive_alignment": {
    "player1_wants": "description",
    "player2_wants": "description",
    "conflict_type": "zero-sum/cooperative/mixed"
  },
  "recommendations": ["how to improve payoff handling"]
}
```
"""
```

### 5.2 Incentive-Outcome Consistency Check

Verify that:
1. Stated player goals match payoff structure
2. Described outcomes align with strategy combinations
3. Incentives imply correct game type

---

## Phase 6: Stress Testing

### 6.1 Stress Test Categories

#### A. Input Ambiguity Stress Tests

| Test Case | Description | Expected Behavior |
|-----------|-------------|-------------------|
| **Hybrid-1** | Scenario with PD + Coordination signals | Identify as hybrid, list both |
| **Hybrid-2** | Bargaining that becomes auction | Detect transition, flag complexity |
| **Underspec-1** | No explicit payoffs | Request clarification or assume |
| **Underspec-2** | Missing player count | Infer from context or ask |
| **Contradictory-1** | "Simultaneous" + "Alice moves first" | Flag contradiction |
| **Contradictory-2** | Payoffs imply cooperation, text implies competition | Flag mismatch |

#### B. Edge Case Stress Tests

| Test Case | Description | Expected Behavior |
|-----------|-------------|-------------------|
| **3+Players** | 4-player public goods game | Handle N-player matrix |
| **Asymmetric** | 2x3 payoff matrix | Handle non-square matrices |
| **Continuous** | Cournot quantity competition | Handle continuous action spaces |
| **Degenerate** | All payoffs equal | Identify degenerate case |
| **No-Equilibrium** | Rock-paper-scissors variant | Find mixed equilibrium only |
| **Multiple-Equilibria** | Coordination with 3+ equilibria | List all, recommend selection |

#### C. Malformed Input Stress Tests

| Test Case | Description | Expected Behavior |
|-----------|-------------|-------------------|
| **Non-Numeric** | "Alice gets 'a lot', Bob gets 'some'" | Convert or request numbers |
| **Circular-Tree** | Sequential game with cycle | Detect cycle, reject or truncate |
| **Missing-BATNA** | Bargaining without outside options | Assume 0 or request |
| **XSS-Injection** | `<script>alert(1)</script>` in input | Sanitize, process normally |
| **Unicode-Heavy** | Emoji-laden scenario description | Handle gracefully |
| **Extremely-Long** | 5000+ word scenario | Truncate or summarize |

#### D. Boundary Stress Tests

| Test Case | Description | Expected Behavior |
|-----------|-------------|-------------------|
| **Zero-Payoffs** | All payoffs are 0 | Handle without division errors |
| **Negative-Payoffs** | All negative payoffs | Process correctly |
| **Huge-Payoffs** | Payoffs in billions | Handle large numbers |
| **Tiny-Payoffs** | Payoffs < 0.001 | Handle precision |
| **Infinite-Game** | Repeated game with no end | Handle truncation assumption |

### 6.2 Stress Test Protocol

For each stress test:

```python
STRESS_TEST_PROTOCOL = """
1. INJECT: Send stress test input to system
2. CAPTURE: Record all outputs (classification, solution, explanation)
3. ANALYZE:
   - Did system crash? → Log crash condition
   - Did system timeout? → Log timeout threshold
   - Did system produce output? → Evaluate quality
4. AUDIT: Use LLM to evaluate response quality
5. CATEGORIZE:
   - PASS: Handled correctly
   - GRACEFUL_FAIL: Failed with good error message
   - SILENT_FAIL: Produced wrong output without warning
   - CRASH: System error
6. RECOMMEND: Specific fix for each failure
"""
```

### 6.3 Load Stress Testing

| Metric | Baseline | Stress | Breaking Point |
|--------|----------|--------|----------------|
| Concurrent Requests | 5 | 25 | 50+ |
| Scenario Length | 100 words | 1000 words | 5000 words |
| Classification Time | <500ms | <2000ms | timeout |
| Memory Usage | <100MB | <500MB | OOM |

---

## Phase 7: Alternative Suggestions Framework

### 7.1 Per-Component Improvement Suggestions

After each scenario audit, generate actionable improvements:

```python
ALTERNATIVE_SUGGESTIONS_PROMPT = """
Based on the audit findings, generate specific improvement suggestions.

AUDIT FINDINGS:
{all_audit_results}

TASK: Generate prioritized improvement suggestions.

## Suggestion Categories:

### 1. Input Preprocessing Improvements
- How should the system better parse inputs?
- What normalization should be applied?
- What validation should be added?

### 2. Classification Rule Improvements
- What new rules should be added?
- What existing rules should be modified?
- What priority changes are needed?

### 3. Payoff Extraction Improvements
- How should payoffs be better extracted?
- What assumptions should be made/avoided?
- What validation is needed?

### 4. Context Understanding Improvements
- What context elements are consistently missed?
- How should extraction be enhanced?
- What domain knowledge is needed?

### 5. Solution Quality Improvements
- How can solutions be more accurate?
- How can edge cases be better handled?
- What verification is needed?

### 6. Explanation Clarity Improvements
- How can explanations be clearer?
- What terminology should be simplified?
- What assumptions should be surfaced?

### 7. Error Handling Improvements
- What errors need better messages?
- What graceful degradation is needed?
- What user guidance is needed?

OUTPUT FORMAT:
```json
{
  "high_priority": [
    {
      "component": "classification",
      "issue": "PD vs Stag Hunt confusion",
      "suggestion": "Add payoff structure rule: check if R > T",
      "effort": "low/medium/high",
      "impact": "high"
    }
  ],
  "medium_priority": [...],
  "low_priority": [...],
  "quick_wins": ["suggestions that are easy and impactful"],
  "architectural_changes": ["suggestions requiring significant refactoring"]
}
```
"""
```

### 7.2 Cross-Scenario Pattern Analysis

After testing all scenarios, identify patterns:

```python
PATTERN_ANALYSIS_PROMPT = """
Analyze audit results across all {n} scenarios to find patterns.

ALL AUDIT RESULTS:
{aggregated_results}

TASK: Identify systematic issues and patterns.

## Pattern Categories:

### 1. Common Input Issues
- What input problems occur frequently?
- What writing patterns cause classification errors?

### 2. Consistent Misclassifications
- Which game types are often confused?
- What signals cause confusion?

### 3. Payoff Extraction Patterns
- What payoff structures are hardest to extract?
- What formats work best?

### 4. Context Gaps
- What context elements are consistently missed?
- What domains have the most gaps?

### 5. Solution Weaknesses
- What game types have solution issues?
- What edge cases fail most?

### 6. Explanation Gaps
- What explanations are consistently unclear?
- What assumptions are unexplained?

OUTPUT FORMAT:
```json
{
  "top_5_issues": [
    {"issue": "description", "frequency": "X/N scenarios", "fix": "suggestion"}
  ],
  "confusion_matrix": {
    "pd_as_stag_hunt": 3,
    "coordination_as_pd": 2,
    ...
  },
  "component_scores": {
    "input_parsing": 82,
    "classification": 78,
    "payoff_extraction": 71,
    "context_understanding": 75,
    "solution_quality": 85,
    "explanation_clarity": 68
  },
  "improvement_roadmap": [
    {"phase": 1, "focus": "component", "actions": ["action1", "action2"]}
  ]
}
```
"""
```

---

## Implementation Plan

### Week 1: Setup and Infrastructure

| Day | Task | Deliverable |
|-----|------|-------------|
| 1 | Create test harness for single-scenario E2E | `tests/e2e_diagnostic/harness.py` |
| 2 | Implement LLM audit prompts | `tests/e2e_diagnostic/prompts.py` |
| 3 | Create scenario loader from examples | `tests/e2e_diagnostic/scenarios.py` |
| 4 | Build result aggregation and reporting | `tests/e2e_diagnostic/reporting.py` |
| 5 | Test harness with 3 sample scenarios | Validation report |

### Week 2: Phase 1-4 Execution

| Day | Task | Deliverable |
|-----|------|-------------|
| 1-2 | Run input quality audits on all 23 scenarios | Input quality report |
| 3 | Run classification audits on all scenarios | Classification accuracy report |
| 4 | Run context understanding audits | Context extraction report |
| 5 | Run payoff/incentive audits | Payoff analysis report |

### Week 3: Stress Testing

| Day | Task | Deliverable |
|-----|------|-------------|
| 1 | Run ambiguity stress tests | Ambiguity handling report |
| 2 | Run edge case stress tests | Edge case report |
| 3 | Run malformed input stress tests | Robustness report |
| 4 | Run boundary stress tests | Boundary handling report |
| 5 | Run load stress tests | Performance report |

### Week 4: Analysis and Improvement

| Day | Task | Deliverable |
|-----|------|-------------|
| 1 | Aggregate all results | Master audit report |
| 2 | Generate pattern analysis | Pattern report |
| 3 | Prioritize improvements | Improvement roadmap |
| 4-5 | Implement top 5 quick wins | Code changes + verification |

---

## Success Metrics

### Primary Metrics

| Metric | Current | Target | Measurement |
|--------|---------|--------|-------------|
| Classification Accuracy | Unknown | >95% | Ground truth comparison |
| Input Parse Success | Unknown | >98% | Parse without error |
| Payoff Extraction Accuracy | Unknown | >90% | LLM audit scores |
| Context Understanding | Unknown | >85% | LLM audit scores |
| Explanation Clarity | Unknown | >80/100 | LLM audit scores |

### Stress Test Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Ambiguity Handling | >90% graceful | PASS or GRACEFUL_FAIL |
| Edge Case Survival | >85% | PASS rate |
| Malformed Input Handling | >95% no crash | No CRASH outcomes |
| Load Test Survival | P95 < 3s at 25 concurrent | Latency measurement |

### Improvement Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Issues Identified | >50 | Count from audits |
| Quick Wins Implemented | >10 | Code changes |
| Classification Rules Added | >5 | New rules in rules.py |
| Test Coverage Increase | +20% | pytest coverage |

---

## Appendix A: Full Scenario Test List

### A.1 Standard Scenarios (from scenario-examples.ts)

1. **Classic 2x2 Games**
   - Friends helping with move (PD variant)
   - Teammates presentation (Coordination)
   - Two firms pricing (Chicken)
   - Climate cooperation (PD)

2. **Bargaining Games**
   - Roommate couch split (Nash Bargaining)
   - Couple gift card (Divide Dollar)
   - Salary negotiation (Alternating Offers)
   - Vendor contract (Ultimatum)

3. **Sequential Games**
   - Classmates project (Trust Game)
   - Market entry (Entry Deterrence)
   - First mover advantage (Stackelberg)

4. **Repeated Games**
   - Weekend hangouts (Repeated PD)
   - Gas stations pricing (Tit-for-Tat)

5. **Multiplayer Games**
   - Roommates internet (Public Goods)
   - Volunteer submission (Volunteer Dilemma)
   - Farmers irrigation (Tragedy of Commons)

6. **Signaling Games**
   - Job certification (Job Market Signaling)
   - Cheap talk party (Cheap Talk)

7. **Auction Games**
   - First-price sealed bid
   - Second-price (Vickrey)
   - All-pay contest

8. **Cooperative Games**
   - Three friends subscription (Cost Sharing)
   - Classmates cost share
   - Firms coalition

### A.2 Custom Edge Case Scenarios

1. **3-Player PD**: Three firms with coordination challenge
2. **Asymmetric Information Bargaining**: Seller knows value, buyer doesn't
3. **Mixed Timing**: Some moves simultaneous, some sequential
4. **Repeated with Learning**: Players update beliefs over rounds
5. **Coalition with Externalities**: Coalition affects non-members

### A.3 Adversarial Scenarios

1. **Contradictory Signals**: "Simultaneous" + sequential language
2. **No Clear Type**: Could be 3+ game types equally
3. **Missing Critical Info**: No payoffs, vague outcomes
4. **Domain-Specific**: Requires domain knowledge (legal, medical)
5. **Cultural Context**: Non-Western framing of competition/cooperation

---

## Appendix B: Audit Result Schema

```typescript
interface ScenarioAuditResult {
  scenarioId: string;
  scenarioName: string;
  timestamp: string;

  inputQualityAudit: {
    overallScore: number; // 1-50
    dimensions: DimensionScore[];
    criticalIssues: string[];
    rewrittenInput: string;
  };

  classificationAudit: {
    isCorrect: boolean;
    classifiedType: string;
    expectedType: string;
    confidence: number;
    suggestedConfidence: number;
    signals: {
      supporting: string[];
      contradicting: string[];
      conflicting: string[];
    };
    missedRules: string[];
  };

  contextAudit: {
    extractionAccuracy: number; // 0-100
    missingElements: MissingElement[];
    misunderstoodElements: MisunderstoodElement[];
    sufficiency: {
      forClassification: boolean;
      forSolving: boolean;
      forExplanation: boolean;
    };
  };

  payoffAudit: {
    accuracy: number; // 0-100
    extractionIssues: ExtractionIssue[];
    structureAnalysis: {
      gameTypeImplied: string;
      matchesClassification: boolean;
      relationshipPattern: string;
    };
    incentiveAlignment: {
      player1Wants: string;
      player2Wants: string;
      conflictType: string;
    };
  };

  solutionAudit: {
    correctness: number; // 0-100
    completeness: number; // 0-100
    actionability: number; // 0-100
    issues: string[];
  };

  explanationAudit: {
    clarity: number; // 0-100
    accuracy: number; // 0-100
    completeness: number; // 0-100
    issues: string[];
  };

  overallScore: number; // weighted average
  priority: 'critical' | 'high' | 'medium' | 'low';
  recommendations: Recommendation[];
}
```

---

## Appendix C: Quick Reference Commands

```bash
# Run single scenario audit
python -m tests.e2e_diagnostic.run --scenario "friends_helping"

# Run all standard scenarios
python -m tests.e2e_diagnostic.run --all

# Run stress tests only
python -m tests.e2e_diagnostic.run --stress

# Generate pattern analysis
python -m tests.e2e_diagnostic.analyze --pattern

# Generate improvement roadmap
python -m tests.e2e_diagnostic.report --roadmap
```

---

## Appendix D: Files to Create/Modify

### New Files
- `tests/e2e_diagnostic/__init__.py`
- `tests/e2e_diagnostic/harness.py` - Main test runner
- `tests/e2e_diagnostic/prompts.py` - All LLM audit prompts
- `tests/e2e_diagnostic/scenarios.py` - Scenario loader
- `tests/e2e_diagnostic/reporting.py` - Result aggregation
- `tests/e2e_diagnostic/stress_tests.py` - Stress test definitions
- `tests/e2e_diagnostic/models.py` - Result data models

### Files to Modify
- `backend/src/game_theory/rules.py` - Add classification rules based on findings
- `backend/src/llm/prompts/classify.py` - Improve disambiguation prompts
- `backend/src/models/game.py` - Add validation based on findings
- `frontend/src/lib/scenario-examples.ts` - Fix issues found in inputs

---

## API Schema Requirements for Evaluation Harness

The backend POST /analyze/ response does **not** include top-level `context` or `payoffs` keys. The evaluation harness must derive context and payoff data from the actual AnalysisResponse schema:

- **Classification**: `response.classification` with `primary_classification`, `confidence`, `reasoning`, `alternative_classifications`. The harness normalises `primary_classification` to `primary_type` for consistency.
- **Context (for context_understanding audit)**: Build from `classification` + `solution.equilibrium.strategies` + first visualization with `type === "matrix"` (use `visualization[].data`). Do not expect `response.context`.
- **Payoffs (for payoff_extraction audit)**: Use `solution.equilibrium.payoffs` (player -> payoff). If empty, fall back to the first `visualization` with `type === "matrix"` and use its `data` (e.g. rows, cols, cells).
- **Solution**: `response.solution` with `recommended_strategy`, `expected_outcome`, `equilibrium` (strategies, payoffs, type). Solution quality is evaluated from this object.
- **Explanation**: `response.explanation` (object with summary, action, opponent_perspective, outcome, insights, caveats, assumptions).

Lessons learned: 0% scores for context_understanding and payoff_extraction in the diagnostic were caused by the harness reading non-existent keys. After mapping to the schema above, re-run the full scenario set to obtain an accurate baseline.

---

## Root Cause Diagnostic: Solver Failures (0% Solution Quality)

The following game types showed 0% or very low solution quality in evaluation. Root causes are input/context shape, not solver math:

| Game Type | Solver | Root Cause |
|-----------|--------|------------|
| nash_bargaining | BargainingSolver | Requires `outside_options` (BATNAs) for both players. Parser often does not extract BATNAs. Mitigation: solver now infers BATNAs from min payoff per player when outside_options is missing. |
| stackelberg, entry_deterrence | ExtensiveFormSolver | Requires `context.actions` for both players and sequential payoffs. Empty or matrix-only actions cause "Could not build game tree". Improve parsing to populate actions and timing for sequential games. |
| cost_sharing_game, voting_game, coalition_game | CooperativeSolver | CharacteristicFunction.from_context expects payoffs with coalition-style outcomes (e.g. "player_1,player_2", "Maya,James"). Matrix-style payoffs do not produce coalition values. Parser or scenario format should supply coalition values. |

Recommendation: Re-run evaluation after harness schema fix; then improve scenario parsing (BATNA extraction, sequential actions, coalition outcome format) to raise solution quality for these types.

---

*This evaluation plan prioritizes actionable insights over comprehensive coverage. By testing one scenario at a time with deep LLM analysis, we can identify specific failure modes and generate concrete improvements for each component.*

FINAL REPORT
======================================================================
Total Scenarios: 20
Average Score: 67.7/100
Classification Accuracy: 100.0%

Component Scores:
  input_parsing: 84.1
  classification: 100.0
  context_understanding: 69.8
  payoff_extraction: 29.8
  solution_quality: 31.6
  explanation_clarity: 89.5

Reports saved to tests\e2e_diagnostic\results:
  summary: summary_20260304_004326.txt
  roadmap: roadmap_20260304_004326.txt
  confusion_matrix: confusion_matrix_20260304_004326.json
  heatmap: component_heatmap_20260304_004326.json
  raw: raw_results_20260304_004326.json