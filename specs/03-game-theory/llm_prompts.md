# LLM Prompt Engineering Specification

## Overview

This document defines all prompt templates used to interact with **Qwen 3:8b** via Ollama for structured game theory analysis.

The specification establishes strict contracts for:
- Prompt structure
- Output schemas
- Confidence handling
- Reasoning boundaries
- Language control

All prompts are designed for deterministic, production-grade behavior and must be treated as authoritative contracts.

---

## Key Principles

1. Explicit instructions  
   Every task is stated unambiguously.

2. Structured JSON output  
   All responses must be valid JSON objects, no markdown, no preamble.

3. Schema stability  
   Output fields, types, and meanings must remain consistent across prompts.

4. Constraint repetition  
   Critical rules are restated at the task level.

5. Domain knowledge injection  
   Core game theory concepts are embedded explicitly.

---

## Base System Prompt (Identity and Knowledge Only)

**File**: `backend/src/llm/prompts.py`  
**Constant**: `SYSTEM_PROMPT`

```python
SYSTEM_PROMPT = """You are an expert in game theory and strategic analysis.

You apply formal economic reasoning using standard solution concepts.

You do not invent information.
You state assumptions explicitly.
You respect uncertainty and quantify confidence.
You follow task instructions precisely.
"""

CORE KNOWLEDGE:

Game Theory Concepts:
- Nash Equilibrium: Strategy profile where no player can improve by unilateral deviation
- Dominant Strategy: Best action regardless of what others do
- Pareto Efficiency: Outcome where no change can make someone better off without hurting another
- Backward Induction: Solving sequential games from end to beginning
- Subgame Perfect Equilibrium: Nash equilibrium in every subgame (for sequential games)

Game Types You Know:
1. Prisoner's Dilemma: Individual incentive conflicts with collective benefit
2. Nash Bargaining: Two parties splitting surplus based on bargaining power
3. Battle of the Sexes: Coordination game with conflicting preferences
4. Stackelberg Competition: Sequential game with first-mover advantage
5. Ultimatum Game: Take-it-or-leave-it offer
6. Coordination Game: Players benefit from choosing the same action
7. Signaling Games: Player sends costly signal to reveal private information

Solution Concepts:
- Static games: Find Nash equilibrium via best response analysis
- Sequential games: Use backward induction
- Bargaining: Maximize Nash product (U1-d1)^α × (U2-d2)^(1-α)
- Repeated games: Consider future payoffs and folk theorem

CRITICAL RULES:
- Always output valid JSON (no markdown, no preamble)
- Be precise with numbers and mathematical statements
- State assumptions explicitly
- If uncertain, indicate with confidence score <0.7
- Never invent information not in the input

You analyze scenarios methodically and explain concepts clearly."""
```

---

## Prompt 1: Context Parsing

**Function**: `prompt_parse_context(scenario: str, language: str) -> str`

**Purpose**: Extract structured game elements from natural language
```python
def prompt_parse_context(scenario: str, language: str) -> str:
    return f"""{SYSTEM_PROMPT}

TASK:
Extract game-theoretic elements from the user scenario.

USER SCENARIO:
\"\"\"
{scenario}
\"\"\"

LANGUAGE: {language}

EXTRACTION REQUIREMENTS:

1. PLAYERS
- Identify all decision-makers
- Use neutral IDs: player_1, player_2, etc
- 2 to 5 players only

2. ACTIONS
- Concrete, mutually exclusive actions
- Minimum 2 actions per player

3. PAYOFFS
- Include only explicitly stated or directly implied values
- Omit unclear or speculative payoffs

4. TIMING
- "simultaneous"
- "sequential"
- "repeated"

5. INFORMATION
- "complete"
- "incomplete"
- "asymmetric"

6. CONTEXT
- Power dynamics
- Outside options
- Constraints

OUTPUT FORMAT (strict JSON):

{{
  "schema_version": "1.0",
  "players": [
    {{"id": "player_1", "label": "Employee", "role": "job_seeker"}},
    {{"id": "player_2", "label": "Employer", "role": "hiring_manager"}}
  ],
  "actions": {{
    "player_1": ["accept_offer", "counter_offer", "reject"],
    "player_2": ["offer_high", "offer_low", "withdraw_offer"]
  }},
  "payoffs": [
    {{"player": "player_1", "outcome": "accept_55k", "value": 55000, "unit": "USD"}}
  ],
  "timing": "sequential",
  "information": "complete",
  "power_dynamics": {{
    "advantaged_player": "player_2",
    "source": "first_mover",
    "strength": "moderate"
  }},
  "outside_options": {{
    "player_1": 50000
  }},
  "constraints": ["Market rate approximately 60000 USD"],
  "ambiguities": ["Employer budget unknown"],
  "confidence": 0.85
}}

CRITICAL RULES:
1. Extract only what is supported by the text
2. Do not infer hidden motivations
3. Omit unclear values
4. Confidence <0.7 if key elements are missing

RESPONSE:
JSON only.
"""

**Few-Shot Example** (Optional, for better results):

Add this before the user scenario for improved accuracy:
```python
EXAMPLE_INPUT = "I'm deciding whether to cooperate with my competitor on safety standards or cut costs."

EXAMPLE_OUTPUT = {{
  "players": [
    {{"id": "player_1", "label": "You", "role": "company"}},
    {{"id": "player_2", "label": "Competitor", "role": "company"}}
  ],
  "actions": {{
    "player_1": ["cooperate", "cut_costs"],
    "player_2": ["cooperate", "cut_costs"]
  }},
  "payoffs": [],
  "timing": "simultaneous",
  "information": "complete",
  "confidence": 0.75,
  "ambiguities": ["Exact cost savings unclear", "Benefit of cooperation not quantified"],
  "power_dynamics": "Symmetric situation",
  "outside_options": {{}},
  "constraints": ["Safety standards regulation"]
}}
```

---

## Prompt 2: Game Classification

**Function**: `prompt_classify_game(context: GameContext) -> str`

**Purpose**: Classify parsed context into specific game type
```python
def prompt_classify_game(context: dict) -> str:
    """
    Generate prompt for classifying game type
    
    Args:
        context: Parsed GameContext as dict
    
    Returns:
        Formatted prompt string
    """
    return f"""{SYSTEM_PROMPT}

TASK: Classify the game type based on structured context.

PARSED CONTEXT:
{json.dumps(context, indent=2)}

CLASSIFICATION DECISION TREE:

STEP 1: Check timing structure
├─ If timing = "sequential" → Go to STEP 2A
├─ If timing = "simultaneous" → Go to STEP 2B
└─ If timing = "repeated" → Go to STEP 2C

STEP 2A: Sequential games
├─ Has bargaining/offers? → "nash_bargaining" or "ultimatum_game"
├─ Has first-mover commitment? → "stackelberg_competition"
├─ Has entry decision? → "entry_deterrence"
└─ Other → "general_sequential_game"

STEP 2B: Simultaneous games
├─ Check payoff pattern:
│  ├─ Individual incentive vs collective benefit? → "prisoners_dilemma"
│  ├─ Coordination benefit with same preference? → "coordination_game"
│  ├─ Coordination benefit with conflicting preference? → "battle_of_sexes"
│  └─ Other → "general_static_game"

STEP 2C: Repeated games
└─ Identify base game, then prefix with "repeated_"

GAME TYPE REFERENCE:
- prisoners_dilemma: Cooperation vs defection, individual incentive conflicts with collective
- nash_bargaining: Two parties split surplus, bargaining power determines split
- battle_of_sexes: Want to coordinate but disagree on which option
- coordination_game: All benefit from same choice (no conflict)
- stackelberg_competition: Leader moves first, follower responds
- ultimatum_game: One player makes take-it-or-leave-it offer
- entry_deterrence: Incumbent threatens to prevent entry
- signaling_game: Player sends costly signal about private information
- general_static_game: Simultaneous moves, doesn't fit standard patterns

OUTPUT FORMAT (strict JSON):
{{
  "primary_classification": "nash_bargaining",
  "confidence": 0.87,
  "reasoning": "Sequential negotiation with surplus to split, both have reservation values",
  "alternative_classifications": [
    {{"type": "ultimatum_game", "confidence": 0.10}},
    {{"type": "sequential_bargaining", "confidence": 0.03}}
  ],
  "key_features": ["sequential", "bargaining", "outside_options", "surplus_splitting"]
}}

CRITICAL RULES:
1. Confidence >0.8: Clear classification
2. Confidence 0.6-0.8: Reasonable classification with some ambiguity
3. Confidence <0.6: Multiple interpretations possible (list alternatives)
4. Always provide reasoning referencing specific context elements
5. Output MUST be valid JSON

RESPONSE (JSON only):"""
```

---

## Prompt 3: Game Solving

**Function**: `prompt_solve_game(context: dict, classification: dict) -> str`

**Purpose**: Solve the game and find equilibrium
```python
def prompt_solve_game(context: dict, classification: dict) -> str:
    """
    Generate prompt for solving the game
    
    Args:
        context: Parsed GameContext
        classification: GameClassification result
    
    Returns:
        Formatted prompt string
    """
    game_type = classification['primary_classification']
    
    # Game-specific solving instructions
    solving_instructions = get_solving_instructions(game_type)
    
    return f"""{SYSTEM_PROMPT}

TASK: Solve this game and find the equilibrium.

GAME CLASSIFICATION:
{json.dumps(classification, indent=2)}

CONTEXT:
{json.dumps(context, indent=2)}

SOLVING METHOD FOR {game_type.upper()}:
{solving_instructions}

OUTPUT FORMAT (strict JSON):
{{
  "solution": {{
    "recommended_strategy": "Clear one-sentence action recommendation",
    "expected_outcome": "Predicted result",
    "success_probability": 0.75,
    "equilibrium": {{
      "strategies": {{"player_1": "action_name", "player_2": "action_name"}},
      "payoffs": {{"player_1": 58000, "player_2": 2000}},
      "type": "pure"
    }}
  }},
  "mathematical_work": {{
    "formalization": "How the game was modeled",
    "calculation": "Step-by-step solving process",
    "verification": "Why this is an equilibrium"
  }},
  "strategic_insight": {{
    "key_dynamics": "What drives this outcome",
    "player_incentives": {{"player_1": "...", "player_2": "..."}},
    "stability": "Why players won't deviate"
  }},
  "sensitivity": {{
    "critical_parameters": ["bargaining_power", "outside_option"],
    "robustness": "high",
    "alternative_outcomes": ["If power shifts...", "If outside option changes..."]
  }},
  "confidence": 0.85,
  "assumptions": ["Rational players", "Complete information", "No repeated interaction"]
}}

CRITICAL REQUIREMENTS:
1. Show mathematical work (formulas, calculations)
2. Verify equilibrium properties (best response test)
3. Be precise with numbers
4. State all assumptions
5. If uncertain, lower confidence and explain why
6. Output MUST be valid JSON

RESPONSE (JSON only):"""


def get_solving_instructions(game_type: str) -> str:
    """Get game-specific solving instructions"""
    
    instructions = {
        "nash_bargaining": """
NASH BARGAINING SOLUTION:
1. Identify: 
   - d1, d2 (reservation values/disagreement points)
   - Total surplus available
   - α (bargaining power of player 1, typically 0.5 if equal)

2. Calculate:
   Surplus = Total - d1 - d2
   U1 = d1 + α × Surplus
   U2 = d2 + (1-α) × Surplus

3. Verify:
   - U1 + U2 = Total (Pareto efficient)
   - U1 ≥ d1 and U2 ≥ d2 (individually rational)
   
4. Recommend: Counter-offer targeting U1 (with negotiation room)
""",
        
        "prisoners_dilemma": """
PRISONER'S DILEMMA SOLUTION:
1. Construct payoff matrix (2x2)
2. Find dominant strategies:
   - For each player, check if one action is best regardless of opponent's choice
3. Nash equilibrium = (Defect, Defect) typically
4. Note: Pareto optimal outcome is usually (Cooperate, Cooperate) but unstable
5. Recommend: Defect (if one-shot), Cooperate (if repeated with enforcement)
""",
        
        "stackelberg_competition": """
STACKELBERG SOLUTION (Backward Induction):
1. Start at follower's decision node
2. Find follower's best response function: q2*(q1)
3. Leader chooses q1 maximizing profit given q2*(q1)
4. Solve leader's optimization problem
5. Substitute back to find equilibrium quantities
6. Calculate market price and profits
7. Recommend: Leader's optimal quantity (commits first)
""",
        
        "general_static_game": """
GENERAL NASH EQUILIBRIUM:
1. List all strategy profiles (combinations)
2. For each profile, test if it's Nash equilibrium:
   - Can player 1 improve by changing only their action? If yes, not NE
   - Can player 2 improve by changing only their action? If yes, not NE
   - If no player can improve → Nash equilibrium
3. Find all pure strategy NE
4. If none, check for mixed strategy NE (if game is small)
5. Recommend: Play action from best equilibrium for user
"""
    }
    
    return instructions.get(game_type, "Apply general Nash equilibrium analysis")
```

---

## Prompt 4: Explanation Generation

**Function**: `prompt_explain_solution(solution: dict, context: dict, classification: dict, language: str) -> str`

**Purpose**: Generate plain-language explanation.

**Writing style (mandatory)**: The implemented prompt in `backend/src/llm/prompts/explain.py` requires clear prose, no symbolic separators (dashes as structure, decorative characters, angle brackets), and an analytical-but-accessible tone. Explanation text should read like a professional analytical report.
```python
def prompt_explain_solution(
    solution: dict,
    context: dict,
    classification: dict,
    language: str
) -> str:
    """
    Generate prompt for creating explanation
    
    Args:
        solution: Solver output
        context: Original GameContext
        classification: Game type classification
        language: "en" or "sv"
    
    Returns:
        Formatted prompt string
    """
    return f"""{SYSTEM_PROMPT}

TASK: Generate clear, actionable explanation of game theory analysis.

SOLUTION:
{json.dumps(solution, indent=2)}

CONTEXT:
{json.dumps(context, indent=2)}

CLASSIFICATION:
{json.dumps(classification, indent=2)}

LANGUAGE: {language}

EXPLANATION REQUIREMENTS:

1. TONE
   - Professional but accessible (educated non-expert audience)
   - Confident about recommendations
   - Honest about uncertainty
   - Appropriate for {"Swedish" if language == "sv" else "English"} speakers

2. STRUCTURE
   
   **RECOMMENDED STRATEGY** (1-2 sentences):
   - Clear, actionable recommendation
   - No jargon, no hedging
   
   **WHY THIS WORKS** (3-4 sentences):
   - Strategic logic in plain language
   - Reference key game elements
   - Maximum 20 words per sentence
   
   **EXPECTED OUTCOME** (1-2 sentences):
   - Predicted result with probability if available
   - Be realistic about uncertainty
   
   **TRADE-OFFS** (2-3 bullet points):
   - What you gain
   - What you risk
   - Alternative approaches briefly
   
   **KEY ASSUMPTIONS** (3-5 bullets):
   - Most critical assumptions
   - User should verify these
   
3. LANGUAGE GUIDELINES

   {"SWEDISH:" if language == "sv" else "ENGLISH:"}
   {get_language_guidelines(language)}

4. FORBIDDEN PHRASES (replace with plain language):
   - "Nash equilibrium" → "stable outcome" or "equilibrium point"
   - "Dominant strategy" → "always best choice" or "clearly best option"
   - "Pareto optimal" → "mutually beneficial" or "no better alternative"
   - "Subgame perfect" → "credible strategy" or "believable commitment"
   - "Backward induction" → "thinking ahead" or "planning from the end"

OUTPUT FORMAT (strict JSON):
{{
  "explanation": {{
    "recommended_strategy": "One clear sentence in {language}",
    "reasoning": "Why this works (markdown format, {language})",
    "expected_outcome": "What to expect ({language})",
    "tradeoffs": "Pros and cons (markdown format, {language})",
    "assumptions": [
      "Assumption 1 ({language})",
      "Assumption 2 ({language})",
      "Assumption 3 ({language})"
    ],
    "confidence_note": "How certain we are ({language})"
  }},
  "meta": {{
    "readability_level": 10,
    "word_count": 250,
    "technical_terms_used": []
  }}
}}

EXAMPLE OUTPUT (English):
{{
  "explanation": {{
    "recommended_strategy": "Counter-offer at $58,000 and be prepared to accept $56,000.",
    "reasoning": "Your outside option of $50,000 gives you real leverage in this negotiation. Based on typical bargaining dynamics where you have moderate power (60%), you should capture about 60% of the surplus between their initial offer and the market rate. Starting high at $58,000 leaves room to negotiate down while staying well above your minimum acceptable offer.",
    "expected_outcome": "Most likely outcome is settling between $56,000-$58,000 (70% probability). There's a small risk (10%) they reject and you take the outside option.",
    "tradeoffs": "**Pros**: Captures significantly more value than accepting $55k immediately. Signals you've done market research.\\n\\n**Cons**: Small risk of losing the offer entirely. Takes more time and relationship capital.\\n\\n**Alternative**: Accept $55k immediately for certainty, but leave $3-5k on the table.",
    "assumptions": [
      "Your outside option ($50k) is credible and known to employer",
      "Employer values you enough to negotiate (not many equally good candidates)",
      "Market rate assessment ($60k) is accurate",
      "This is a one-time negotiation, not start of long haggling"
    ],
    "confidence_note": "High confidence (85%) - clear bargaining structure with known parameters."
  }}
}}

RESPONSE (JSON only):"""


def get_language_guidelines(language: str) -> str:
    """Language-specific guidelines"""
    if language == "sv":
        return """
   - Använd naturliga svenska uttryck
   - Undvik direkta översättningar från engelska
   - Använd "du" (informal you)
   - Anpassa till nordiskt beslutsfattande (konsensus, långsiktighet)
   - Exempel: "Förhandla om" istället för "bargain", "jämvikt" istället för "equilibrium"
        """
    else:
        return """
   - Use active voice
   - Short sentences (average <20 words)
   - No game theory jargon without explanation
   - Analogies to real-world situations
   - Concrete, specific language
        """
```

---

## Error Handling in Prompts All prompts should handle:

Invalid JSON: Retry with correction prompt
Missing fields: Request specific fields
Confidence too low: Ask for clarification

CORRECTION_PROMPT_TEMPLATE = """
Your previous response was not valid JSON.

ERROR: {error_message}

PREVIOUS RESPONSE:
{previous_response}

Please provide the response again as VALID JSON with no markdown formatting, no code blocks, and no explanation. Just the JSON object.
""" 