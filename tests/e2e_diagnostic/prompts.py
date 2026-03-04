"""
LLM audit prompts for E2E diagnostic testing.

Each prompt is designed to extract specific, actionable insights about
a single aspect of the game theory classification system.
"""


class AuditPrompts:
    """Collection of LLM audit prompts for diagnostic testing."""

    # =========================================================================
    # Phase 1: Input Quality Audit
    # =========================================================================

    INPUT_QUALITY_AUDIT = """
You are an expert input quality auditor for a game theory classification system.

SCENARIO INPUT:
{scenario_description}

TASK: Evaluate this input on 10 dimensions. For each dimension, provide:
1. Score (1-5, where 5 is best)
2. Specific issues found (be precise)
3. Suggested improvement

## Evaluation Dimensions:

### 1. Player Clarity (Are all players explicitly identified?)
- Are players named or identified with roles?
- Is the number of players unambiguous?
- Are player relationships clear?

### 2. Action Explicitness (Are available choices clearly stated?)
- Are actions listed or can they be inferred?
- Are actions discrete or continuous?
- Are action constraints mentioned?

### 3. Payoff Completeness (Are outcomes quantified?)
- Are payoffs given as numbers or described qualitatively?
- Are all outcome combinations covered?
- Can payoffs be compared across players?

### 4. Timing Signals (Is move order clear?)
- Does it indicate simultaneous or sequential?
- If sequential, is the order specified?
- Are timing keywords present (e.g., "first", "then", "at the same time")?

### 5. Information Structure (What does each player know?)
- Is it clear what each player knows when deciding?
- Are there hidden/private elements?
- Is there signaling or uncertainty?

### 6. Incentive Alignment (What does each player want?)
- Are player goals/motivations stated?
- Are incentives cooperative, competitive, or mixed?
- Are outside options (BATNAs) mentioned?

### 7. Constraint Specification (What rules apply?)
- Are there rules limiting behavior?
- Are enforcement mechanisms mentioned?
- Are there resource/budget limits?

### 8. Context Sufficiency (Is there enough background?)
- Is there enough context to understand the situation?
- Are domain-specific terms explained?
- Is the importance/stakes clear?

### 9. Ambiguity Level (Are there conflicting signals?)
- Could this scenario fit multiple game categories?
- Are there unresolved or contradictory details?
- Are there multiple valid interpretations?

### 10. Natural Language Quality (Is writing clear?)
- Is the writing grammatically correct?
- Is it concise and unambiguous?
- Is jargon avoided or explained?

Respond with valid JSON only:
{{
  "overall_score": <10-50>,
  "dimensions": [
    {{
      "name": "Player Clarity",
      "score": <1-5>,
      "issues": ["specific issue 1", "specific issue 2"],
      "improvement": "how to fix"
    }},
    {{
      "name": "Action Explicitness",
      "score": <1-5>,
      "issues": [],
      "improvement": ""
    }},
    {{
      "name": "Payoff Completeness",
      "score": <1-5>,
      "issues": [],
      "improvement": ""
    }},
    {{
      "name": "Timing Signals",
      "score": <1-5>,
      "issues": [],
      "improvement": ""
    }},
    {{
      "name": "Information Structure",
      "score": <1-5>,
      "issues": [],
      "improvement": ""
    }},
    {{
      "name": "Incentive Alignment",
      "score": <1-5>,
      "issues": [],
      "improvement": ""
    }},
    {{
      "name": "Constraint Specification",
      "score": <1-5>,
      "issues": [],
      "improvement": ""
    }},
    {{
      "name": "Context Sufficiency",
      "score": <1-5>,
      "issues": [],
      "improvement": ""
    }},
    {{
      "name": "Ambiguity Level",
      "score": <1-5>,
      "issues": [],
      "improvement": ""
    }},
    {{
      "name": "Natural Language Quality",
      "score": <1-5>,
      "issues": [],
      "improvement": ""
    }}
  ],
  "critical_issues": ["most important problems that could cause misclassification"],
  "rewritten_input": "improved version of the scenario that addresses the issues"
}}
"""

    # =========================================================================
    # Phase 2: Classification Accuracy Audit
    # =========================================================================

    CLASSIFICATION_AUDIT = """
You are a game theory classification expert auditing a classification decision.

SCENARIO:
{scenario_description}

SYSTEM CLASSIFICATION:
- Primary Type: {classified_type}
- Confidence: {confidence}%
- Alternatives Considered: {alternatives}
- Reasoning: {reasoning}

GROUND TRUTH (expected type):
{expected_type}

TASK: Evaluate this classification decision rigorously.

## Audit Questions:

### 1. Correctness
- Is "{classified_type}" the correct game type for this scenario?
- If incorrect, what should it be and why?

### 2. Confidence Calibration
- Is {confidence}% an appropriate confidence level?
- Should it be higher or lower? Justify.

### 3. Alternative Analysis
- Were the right alternatives considered?
- Are there alternatives that should have been included?

### 4. Signal Analysis
- What signals in the input support "{classified_type}"?
- What signals contradict it or suggest another type?
- Are there conflicting signals?

### 5. Structural Match
- Does the scenario structure match "{classified_type}"?
- Player count appropriate? Action space correct? Timing right?

### 6. Edge Case Detection
- Is this a borderline/hybrid case?
- Could it legitimately be multiple types?

Respond with valid JSON only:
{{
  "correctness": {{
    "is_correct": true|false,
    "should_be": "correct type if different, or same as classified_type",
    "explanation": "detailed reasoning"
  }},
  "confidence_calibration": {{
    "current": {confidence},
    "suggested": <0-100>,
    "reason": "why adjust or keep"
  }},
  "signals": {{
    "supporting": ["signal that supports the classification"],
    "contradicting": ["signal that contradicts it"],
    "conflicting": ["signal that could go either way"]
  }},
  "structural_match": {{
    "player_count_correct": true|false,
    "action_space_correct": true|false,
    "timing_correct": true|false,
    "issues": ["structural mismatch details"]
  }},
  "missed_rules": ["classification rules that should have fired but didn't"],
  "is_hybrid": true|false,
  "hybrid_types": ["list of types if hybrid"],
  "improvement_suggestions": ["specific improvements to classification logic"]
}}
"""

    # =========================================================================
    # Phase 3: Context Understanding Audit
    # =========================================================================

    CONTEXT_UNDERSTANDING_AUDIT = """
You are auditing whether a game theory system correctly understood a scenario.

SCENARIO:
{scenario_description}

SYSTEM'S EXTRACTED CONTEXT:
{extracted_context}

TASK: Evaluate context extraction completeness and accuracy.

## What Should Be Extracted:

### 1. Players
- Who are all the players? Are any missing?
- What are their roles and relationships?

### 2. Decisions
- What choices does each player face?
- When do they decide (timing)?
- Are decisions reversible?

### 3. Outcomes
- What outcomes are possible?
- How do outcomes depend on choices?

### 4. Payoffs
- What does each player gain/lose?
- Are payoffs monetary or other?
- Are they comparable across players?

### 5. Incentives
- What does each player ultimately want?
- Are they cooperating or competing?
- What are their outside options?

### 6. Information
- What does each player know?
- What is hidden or private?
- Is there signaling or learning?

### 7. Constraints
- What rules govern the interaction?
- Are there commitments or enforcement?
- Are there time/budget limits?

### 8. Background
- What broader context is relevant?
- What is at stake?
- What social/cultural factors matter?

Respond with valid JSON only:
{{
  "extraction_accuracy": <0-100>,
  "missing_elements": [
    {{
      "element": "what's missing",
      "importance": "high|medium|low",
      "impact": "how it affects analysis"
    }}
  ],
  "misunderstood_elements": [
    {{
      "element": "what was misunderstood",
      "extracted": "what system got",
      "actual": "what it should be"
    }}
  ],
  "context_sufficiency": {{
    "for_classification": true|false,
    "for_solving": true|false,
    "for_explanation": true|false
  }},
  "critical_gaps": ["most important missing context"],
  "recommendations": ["how to improve context extraction"]
}}
"""

    # =========================================================================
    # Phase 4: Payoff Structure Audit
    # =========================================================================

    PAYOFF_AUDIT = """
You are auditing payoff structure extraction and analysis for a game theory system.

SCENARIO:
{scenario_description}

EXTRACTED PAYOFFS:
{payoff_structure}

NOTE: EXTRACTED PAYOFFS may be in different formats depending on game type:
- matrix_data: 2D payoff matrix (row/column player actions and payoffs)
- game_tree_data: nodes and edges with payoffs for sequential games
- shapley_data: Shapley value / power index allocation for cooperative games
- bid_strategy_data: value-to-bid curve and bidder points for auctions
- bargaining_solution: equilibrium_split, reservation values, total surplus for bargaining
- Or a direct player_id-to-value map (e.g. equilibrium payoffs or bid amounts)

CLASSIFIED GAME TYPE: {game_type}

TASK: Evaluate payoff extraction accuracy and whether payoffs support the classification.
Apply the dimensions that fit the payoff structure; omit or adapt dimensions that do not apply.

## Audit Dimensions:

### 1. Payoff Identification
- Were all payoffs (or allocations/bids/splits) correctly identified from the scenario?
- Are values numeric or need conversion from qualitative descriptions?
- Are units consistent?

### 2. Player Assignment (matrix games) / Structure (non-matrix)
- For matrix_data: Are payoffs correctly assigned to the right players? Is matrix ordering correct (row player, column player)?
- For game_tree_data: Are node/edge payoffs correct? Is outcome coverage complete? Consistent with scenario?
- For shapley_data: Do allocations sum correctly? Do they reflect coalition values if present?
- For bid_strategy_data: Is value-to-bid mapping correct? Consistent with auction type (e.g. shading for first-price, truthful for second-price)?
- For bargaining_solution: Is the split, BATNAs, and surplus consistent with the scenario?

### 3. Outcome Coverage (matrix / game tree)
- For matrix: Are all strategy combinations covered? Any missing outcomes?
- For game tree: Are all terminal nodes and paths covered?
- For other structures: Is the extracted structure complete?

### 4. Payoff Relationships (when structure is matrix-like)
- For PD-like games: Is T > R > P > S?
- For coordination: Is R > T (mutual cooperation preferred)?
- For zero-sum: Do payoffs sum to zero/constant?
- For bargaining: Are reservation values sensible?
- Skip or mark N/A if the payoff structure is not a matrix.

### 5. BATNA/Outside Options
- Are reservation values (BATNAs) identified where relevant (bargaining)?
- Are they reasonable given the scenario?

### 6. Incentive Consistency
- Do extracted payoffs match the described incentives?
- Does the payoff structure support the equilibrium/solution analysis?

### 7. Normalization and Missing Information
- Should payoffs be normalized? Are scales comparable across players?
- What payoff info is missing? What assumptions were made? Are they reasonable?

Respond with valid JSON only:
{{
  "payoff_accuracy": <0-100>,
  "extraction_issues": [
    {{
      "issue": "description of problem",
      "severity": "high|medium|low",
      "fix": "how to fix it"
    }}
  ],
  "structure_analysis": {{
    "game_type_implied": "what payoff structure suggests the game type should be",
    "matches_classification": true|false,
    "relationship_pattern": "e.g., T>R>P>S or R>T>P>S or N/A for non-matrix",
    "mismatch_details": "if doesn't match, explain why"
  }},
  "incentive_alignment": {{
    "player1_wants": "what player 1 is optimizing for",
    "player2_wants": "what player 2 is optimizing for",
    "conflict_type": "zero-sum|cooperative|mixed-motive"
  }},
  "batna_analysis": {{
    "identified": true|false,
    "values": {{"player1": null, "player2": null}},
    "reasonable": true|false
  }},
  "assumptions_made": ["list of assumptions about payoffs"],
  "recommendations": ["how to improve payoff extraction"]
}}
"""

    # =========================================================================
    # Phase 5: Solution Quality Audit
    # =========================================================================

    SOLUTION_QUALITY_AUDIT = """
You are auditing the solution quality for a game theory analysis.

SCENARIO:
{scenario_description}

GAME TYPE: {game_type}

SOLUTION PROVIDED:
{solution}

TASK: Evaluate solution correctness, completeness, and actionability.

## Audit Dimensions:

### 1. Mathematical Correctness
- Is the equilibrium computation correct?
- Are probabilities valid (sum to 1, non-negative)?
- Are payoff calculations accurate?

### 2. Completeness
- Are all equilibria identified (pure and mixed)?
- Are all players' strategies covered?
- Is Pareto optimality analyzed?

### 3. Verification
- Does the solution satisfy Nash conditions?
- Could any player profitably deviate?
- Are the verification steps shown?

### 4. Actionability
- Can the user act on this advice?
- Are recommendations clear and specific?
- Is the "what to do" obvious?

### 5. Edge Cases
- Are edge cases handled (ties, multiple equilibria)?
- Are degenerate cases noted?
- Are assumptions stated?

### 6. Format
- Is the solution well-organized?
- Are key results highlighted?
- Is it easy to understand?

Respond with valid JSON only:
{{
  "correctness": <0-100>,
  "completeness": <0-100>,
  "actionability": <0-100>,
  "verification_passed": true|false,
  "issues": [
    {{
      "issue": "what's wrong",
      "severity": "high|medium|low",
      "fix": "how to fix"
    }}
  ],
  "missing_elements": ["what should be included but isn't"],
  "equilibria_found": {{
    "pure": <count>,
    "mixed": <count>,
    "expected_pure": <count>,
    "expected_mixed": <count>
  }},
  "recommendations": ["how to improve solution quality"]
}}
"""

    # =========================================================================
    # Phase 6: Explanation Clarity Audit
    # =========================================================================

    EXPLANATION_CLARITY_AUDIT = """
You are auditing the explanation quality for a game theory analysis.

SCENARIO:
{scenario_description}

GAME TYPE: {game_type}

EXPLANATION PROVIDED:
{explanation}

TARGET AUDIENCE: Non-expert users seeking practical advice.

TASK: Evaluate explanation clarity, accuracy, and usefulness.

## Audit Dimensions:

### 1. Clarity
- Is the language accessible to non-experts?
- Are technical terms explained?
- Is the structure logical?

### 2. Accuracy
- Is the explanation technically correct?
- Are any simplifications misleading?
- Are caveats and limitations noted?

### 3. Completeness
- Are all important aspects covered?
- Is the "why" explained, not just the "what"?
- Are assumptions surfaced?

### 4. Relevance
- Is the explanation tailored to this specific scenario?
- Are generic explanations avoided?
- Is context-specific advice given?

### 5. Actionability
- Is it clear what the user should do?
- Are next steps suggested?
- Are alternatives discussed?

### 6. Engagement
- Is the explanation engaging?
- Are examples or analogies used well?
- Is it the right length?

Respond with valid JSON only:
{{
  "clarity": <0-100>,
  "accuracy": <0-100>,
  "completeness": <0-100>,
  "relevance": <0-100>,
  "actionability": <0-100>,
  "engagement": <0-100>,
  "issues": [
    {{
      "issue": "what's unclear or wrong",
      "location": "which part of explanation",
      "fix": "how to improve"
    }}
  ],
  "jargon_found": ["technical terms that need explanation"],
  "missing_sections": ["what should be explained but isn't"],
  "assumptions_not_stated": ["unstated assumptions"],
  "recommendations": ["how to improve explanation"],
  "rewritten_section": "example of improved explanation for worst section"
}}
"""

    # =========================================================================
    # Stress Test Audit
    # =========================================================================

    STRESS_TEST_AUDIT = """
You are auditing how a game theory system handled a stress test input.

STRESS TEST CATEGORY: {category}
TEST NAME: {test_name}
TEST DESCRIPTION: {test_description}

INPUT PROVIDED:
{input}

SYSTEM RESPONSE:
{response}

EXPECTED BEHAVIOR: {expected_behavior}

TASK: Evaluate how well the system handled this challenging input.

## Audit Questions:

### 1. Outcome Classification
- PASS: Handled correctly
- GRACEFUL_FAIL: Failed but with good error message
- SILENT_FAIL: Produced wrong output without warning
- CRASH: System error
- TIMEOUT: Took too long

### 2. Error Handling
- Did the system detect the problem?
- Was the error message helpful?
- Did it guide the user to fix the issue?

### 3. Robustness
- Did the system avoid crashing?
- Did it handle edge cases gracefully?
- Did it make reasonable assumptions?

### 4. Recovery Suggestions
- How should the system be improved to handle this case?
- What validation should be added?
- What error messages would help?

Respond with valid JSON only:
{{
  "outcome": "PASS|GRACEFUL_FAIL|SILENT_FAIL|CRASH|TIMEOUT",
  "outcome_details": "why this outcome",
  "problem_detected": true|false,
  "error_message_quality": <0-100>,
  "robustness_score": <0-100>,
  "issues_found": ["specific problems in handling"],
  "validation_needed": ["what input validation to add"],
  "error_message_suggestion": "better error message text",
  "code_fix_suggestion": "how to fix in code",
  "test_should_pass": true|false
}}
"""

    # =========================================================================
    # Cross-Scenario Pattern Analysis
    # =========================================================================

    PATTERN_ANALYSIS = """
You are analyzing patterns across multiple scenario audit results.

AUDIT RESULTS SUMMARY:
{aggregated_results}

TASK: Identify systematic patterns and prioritized improvements.

## Analysis Questions:

### 1. Common Input Issues
- What input problems occur most frequently?
- What writing patterns cause classification errors?

### 2. Classification Patterns
- Which game types are most often confused?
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
- What assumptions go unexplained?

Respond with valid JSON only:
{{
  "top_issues": [
    {{
      "issue": "description",
      "frequency": "X out of N scenarios",
      "component": "input|classification|context|payoff|solution|explanation",
      "fix": "how to fix"
    }}
  ],
  "confusion_patterns": [
    {{
      "confused_pair": ["type_a", "type_b"],
      "frequency": <count>,
      "distinguishing_feature": "what should separate them"
    }}
  ],
  "component_scores": {{
    "input_parsing": <0-100>,
    "classification": <0-100>,
    "payoff_extraction": <0-100>,
    "context_understanding": <0-100>,
    "solution_quality": <0-100>,
    "explanation_clarity": <0-100>
  }},
  "improvement_roadmap": [
    {{
      "priority": 1,
      "component": "which component",
      "action": "what to do",
      "impact": "expected improvement",
      "effort": "low|medium|high"
    }}
  ],
  "quick_wins": ["easy high-impact improvements"],
  "architectural_changes": ["larger changes needed"]
}}
"""

    # =========================================================================
    # Alternative Suggestion Generation
    # =========================================================================

    GENERATE_ALTERNATIVES = """
Based on the audit findings, generate specific improvement suggestions.

SCENARIO: {scenario_name}
AUDIT FINDINGS:
{audit_results}

TASK: Generate prioritized, actionable improvement suggestions.

## Suggestion Categories:

### 1. Input Preprocessing
- How should inputs be better parsed?
- What normalization needed?
- What validation to add?

### 2. Classification Rules
- What new rules to add?
- What rules to modify?
- What priority changes needed?

### 3. Payoff Extraction
- How to better extract payoffs?
- What assumptions to make/avoid?
- What validation needed?

### 4. Context Understanding
- What context elements consistently missed?
- How to enhance extraction?
- What domain knowledge needed?

### 5. Solution Quality
- How to improve accuracy?
- How to handle edge cases better?
- What verification needed?

### 6. Explanation Clarity
- How to be clearer?
- What terminology to simplify?
- What assumptions to surface?

### 7. Error Handling
- What errors need better messages?
- What graceful degradation needed?
- What user guidance needed?

Respond with valid JSON only:
{{
  "high_priority": [
    {{
      "component": "classification|payoff|context|solution|explanation",
      "issue": "specific problem",
      "suggestion": "specific fix",
      "effort": "low|medium|high",
      "impact": "low|medium|high",
      "code_location": "file and function to modify"
    }}
  ],
  "medium_priority": [...],
  "low_priority": [...],
  "quick_wins": ["easy, high-impact suggestions"],
  "code_changes": [
    {{
      "file": "path to file",
      "function": "function to modify",
      "change": "what to change",
      "reason": "why"
    }}
  ]
}}
"""

    @classmethod
    def get_prompt(cls, prompt_name: str, **kwargs) -> str:
        """Get a prompt by name and format with provided kwargs."""
        prompt_map = {
            "input_quality": cls.INPUT_QUALITY_AUDIT,
            "classification": cls.CLASSIFICATION_AUDIT,
            "context": cls.CONTEXT_UNDERSTANDING_AUDIT,
            "payoff": cls.PAYOFF_AUDIT,
            "solution": cls.SOLUTION_QUALITY_AUDIT,
            "explanation": cls.EXPLANATION_CLARITY_AUDIT,
            "stress_test": cls.STRESS_TEST_AUDIT,
            "pattern_analysis": cls.PATTERN_ANALYSIS,
            "alternatives": cls.GENERATE_ALTERNATIVES,
        }

        if prompt_name not in prompt_map:
            raise ValueError(f"Unknown prompt: {prompt_name}. Available: {list(prompt_map.keys())}")

        return prompt_map[prompt_name].format(**kwargs)
