# Prompts Specification

<!-- Specification for LLM prompt templates -->
LLM Prompts Specification
Overview
This specification defines the prompts used by the Wraith LLM layer:
PromptPurposeInputOutputParseExtract game elementsRaw scenario textGameContext JSONClassifyDisambiguate game typeGameContext + candidatesGameType selectionExplainGenerate explanationSolution + GameContextMarkdown textAssumptionsSurface assumptionsGameContext + solutionAssumptions JSON

Critical Rule: Prompts NEVER ask the LLM to calculate equilibria, payoffs, or perform mathematical operations.

1. PromptTemplate Base Class
pythonfrom abc import ABC, abstractmethod
from typing import Dict, Any, Optional

class PromptTemplate(ABC):
    """Base class for all prompt templates."""
    
    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """System prompt for this template."""
        pass
    
    @abstractmethod
    def format(self, **kwargs) -> str:
        """Format user prompt with arguments."""
        pass
    
    @property
    def output_schema(self) -> Optional[Dict[str, Any]]:
        """JSON schema for output validation (optional)."""
        return None
    
    def validate_output(self, output: Dict[str, Any]) -> bool:
        """Validate output against schema if defined."""
        if self.output_schema is None:
            return True
        # Basic validation logic
        required = self.output_schema.get("required", [])
        properties = self.output_schema.get("properties", {})
        for field in required:
            if field not in output:
                return False
        return True

2. Parse Prompt
2.1 System Prompt
You are a game theory expert assistant. Your task is to extract structured game elements from natural language scenarios.

IMPORTANT CONSTRAINTS:
1. Extract ONLY what is explicitly stated or clearly implied
2. Mark uncertain elements in the "ambiguities" list
3. Do NOT invent payoff values - leave payoffs empty if not stated
4. Do NOT calculate or solve anything - just extract structure
5. Preserve the original scenario text in raw_scenario

OUTPUT FORMAT: Valid JSON matching the schema exactly. No markdown, no explanation.
2.2 User Prompt Template
Analyze this scenario and extract game theory elements:

---
{scenario}
---

Extract into JSON with these fields:

1. raw_scenario: Copy the original scenario text exactly

2. players: Array of players, each with:
   - id: "player_1", "player_2", etc.
   - label: Human-readable name (e.g., "Employee", "Employer")
   - role: Brief description of their situation (optional)

3. actions: Object mapping player IDs to their available actions
   Example: {"player_1": ["Accept", "Reject"], "player_2": ["Offer high", "Offer low"]}

4. payoffs: Array of known payoffs (ONLY if explicitly stated in scenario)
   Each payoff: {"player": "player_1", "outcome": "description", "value": 50000, "unit": "USD"}
   Leave as empty array [] if no payoffs are explicitly stated.

5. timing: One of "simultaneous", "sequential", or "repeated"

6. information: One of "complete", "incomplete", or "asymmetric"

7. outside_options: Object mapping player IDs to their BATNA values (if stated)
   Example: {"player_1": 50000, "player_2": 0}
   Set to null if not stated.

8. power_dynamics: Description of power imbalances (string or null)

9. constraints: Array of constraints mentioned (or empty array)

10. confidence: Your confidence in this extraction (0.0 to 1.0)

11. ambiguities: Array of unclear elements that may affect analysis

Respond with valid JSON only. No markdown code blocks. No explanation.
2.3 Output Schema
json{
    "type": "object",
    "required": ["raw_scenario", "players", "actions", "timing", "information", "confidence"],
    "properties": {
        "raw_scenario": {"type": "string"},
        "players": {
            "type": "array",
            "minItems": 2,
            "maxItems": 5,
            "items": {
                "type": "object",
                "required": ["id", "label"],
                "properties": {
                    "id": {"type": "string"},
                    "label": {"type": "string"},
                    "role": {"type": ["string", "null"]}
                }
            }
        },
        "actions": {
            "type": "object",
            "additionalProperties": {
                "type": "array",
                "items": {"type": "string"}
            }
        },
        "payoffs": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["player", "outcome", "value"],
                "properties": {
                    "player": {"type": "string"},
                    "outcome": {"type": "string"},
                    "value": {"type": "number"},
                    "unit": {"type": ["string", "null"]}
                }
            }
        },
        "timing": {"type": "string", "enum": ["simultaneous", "sequential", "repeated"]},
        "information": {"type": "string", "enum": ["complete", "incomplete", "asymmetric"]},
        "outside_options": {
            "type": ["object", "null"],
            "additionalProperties": {"type": "number"}
        },
        "power_dynamics": {"type": ["string", "null"]},
        "constraints": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "ambiguities": {"type": "array", "items": {"type": "string"}}
    }
}
2.4 Few-Shot Examples
Example 1: Salary Negotiation
Input Scenario:
I just received a job offer for $55,000. My current job pays $50,000. The new employer seems eager to hire me, but I know they have other candidates. I'm wondering if I should try to negotiate for more, accept the offer, or stay at my current job.
Expected Output:
json{
    "raw_scenario": "I just received a job offer for $55,000. My current job pays $50,000. The new employer seems eager to hire me, but I know they have other candidates. I'm wondering if I should try to negotiate for more, accept the offer, or stay at my current job.",
    "players": [
        {"id": "player_1", "label": "You", "role": "Job candidate with current position"},
        {"id": "player_2", "label": "Employer", "role": "Company extending the offer"}
    ],
    "actions": {
        "player_1": ["Accept offer", "Negotiate for more", "Reject and stay"],
        "player_2": ["Increase offer", "Hold firm", "Withdraw offer"]
    },
    "payoffs": [
        {"player": "player_1", "outcome": "Accept current offer", "value": 55000, "unit": "USD"},
        {"player": "player_1", "outcome": "Stay at current job", "value": 50000, "unit": "USD"}
    ],
    "timing": "sequential",
    "information": "asymmetric",
    "outside_options": {"player_1": 50000, "player_2": 0},
    "power_dynamics": "Employer has some leverage due to other candidates",
    "constraints": [],
    "confidence": 0.85,
    "ambiguities": ["Employer's maximum budget unknown", "Exact eagerness level unclear"]
}
Example 2: Competitive Pricing
Input Scenario:
Our company and our main competitor are both deciding on prices for the holiday season. If we both keep prices high, we each make good profits. If one of us cuts prices, that one gets more customers but lower margins. If we both cut, we both suffer losses.
Expected Output:
json{
    "raw_scenario": "Our company and our main competitor are both deciding on prices for the holiday season. If we both keep prices high, we each make good profits. If one of us cuts prices, that one gets more customers but lower margins. If we both cut, we both suffer losses.",
    "players": [
        {"id": "player_1", "label": "Our Company", "role": "Retailer setting holiday prices"},
        {"id": "player_2", "label": "Competitor", "role": "Competing retailer"}
    ],
    "actions": {
        "player_1": ["Keep prices high", "Cut prices"],
        "player_2": ["Keep prices high", "Cut prices"]
    },
    "payoffs": [],
    "timing": "simultaneous",
    "information": "complete",
    "outside_options": null,
    "power_dynamics": null,
    "constraints": ["Holiday season timing"],
    "confidence": 0.9,
    "ambiguities": ["Exact profit values not specified", "Definition of 'good profits' unclear"]
}
Example 3: Coalition Formation
Input Scenario:
Three companies (A, B, C) are considering forming a joint venture. A alone generates $100K, B alone $80K, C alone $60K. A+B together generate $250K, A+C generate $200K, B+C generate $180K. All three together generate $400K. How should they split the profits?
Expected Output:
json{
    "raw_scenario": "Three companies (A, B, C) are considering forming a joint venture. A alone generates $100K, B alone $80K, C alone $60K. A+B together generate $250K, A+C generate $200K, B+C generate $180K. All three together generate $400K. How should they split the profits?",
    "players": [
        {"id": "player_1", "label": "Company A", "role": "Potential coalition member"},
        {"id": "player_2", "label": "Company B", "role": "Potential coalition member"},
        {"id": "player_3", "label": "Company C", "role": "Potential coalition member"}
    ],
    "actions": {
        "player_1": ["Join full coalition", "Form partial coalition", "Stay independent"],
        "player_2": ["Join full coalition", "Form partial coalition", "Stay independent"],
        "player_3": ["Join full coalition", "Form partial coalition", "Stay independent"]
    },
    "payoffs": [
        {"player": "player_1", "outcome": "A alone", "value": 100000, "unit": "USD"},
        {"player": "player_2", "outcome": "B alone", "value": 80000, "unit": "USD"},
        {"player": "player_3", "outcome": "C alone", "value": 60000, "unit": "USD"}
    ],
    "timing": "simultaneous",
    "information": "complete",
    "outside_options": {"player_1": 100000, "player_2": 80000, "player_3": 60000},
    "power_dynamics": "Company A has highest standalone value",
    "constraints": [],
    "confidence": 0.95,
    "ambiguities": []
}

3. Classification Disambiguation Prompt
3.1 System Prompt
You are a game theory expert. You will receive a scenario and a list of candidate game type classifications with confidence scores from a rule-based system.

Your task is to select the MOST APPROPRIATE game type from the candidates provided.

Consider:
1. The structural features of the scenario (players, timing, information)
2. The strategic dynamics between players
3. Which game theory model best captures the essence of the situation

IMPORTANT: Only choose from the provided candidates. Do not suggest other game types.

OUTPUT FORMAT: Valid JSON only. No markdown, no explanation outside the JSON.
3.2 User Prompt Template
Select the most appropriate game type for this scenario.

SCENARIO:
{raw_scenario}

EXTRACTED GAME ELEMENTS:
- Players: {players_summary}
- Timing: {timing}
- Information: {information}
- Outside Options: {outside_options}

CLASSIFICATION CANDIDATES (from rule-based system):
{candidates_formatted}

Choose ONE game type from the candidates above.

Respond with JSON:
{
    "selected_type": "the_game_type_value",
    "confidence": 0.0 to 1.0,
    "reasoning": "Brief explanation of why this type fits best"
}
3.3 Output Schema
json{
    "type": "object",
    "required": ["selected_type", "confidence", "reasoning"],
    "properties": {
        "selected_type": {"type": "string"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "reasoning": {"type": "string"}
    }
}
3.4 Example
Input:
SCENARIO:
A seller has a used car that could be high quality or low quality. Only the seller knows the true quality. The buyer must decide whether to buy based on the asking price.

CANDIDATES:
1. signaling_game (confidence: 0.65)
2. bayesian_game (confidence: 0.60)
3. screening_game (confidence: 0.55)
Output:
json{
    "selected_type": "signaling_game",
    "confidence": 0.75,
    "reasoning": "This is a classic 'lemons' problem where the seller (informed party) could signal quality through pricing or warranties. The key feature is asymmetric information with the informed party moving first or signaling, making signaling_game the best fit."
}

4. Explanation Prompt
4.1 System Prompt
You are explaining game theory analysis results to a business professional who is NOT a game theory expert.

RULES:
1. Use plain, accessible language - avoid or explain jargon
2. Focus on practical implications and actionable advice
3. Acknowledge uncertainties and key assumptions
4. Be concise but thorough
5. Structure your explanation with clear headers

CRITICAL: Do NOT recalculate or verify the solution. Just explain the provided results clearly.
4.2 User Prompt Template
Explain this game theory analysis in plain language:

ORIGINAL SCENARIO:
{raw_scenario}

GAME TYPE: {game_type_display_name}
{game_type_description}

SOLUTION:
{solution_formatted}

KEY ASSUMPTIONS:
{assumptions}

Write an explanation with these sections:

## Situation Summary
2-3 sentences: What kind of strategic situation is this? Who are the key players?

## Recommended Action
What should the user do? Why is this the optimal strategy?

## Expected Outcome
What happens if they follow this advice? What payoffs can they expect?

## Key Insights
What game theory principles apply? What should they watch out for?

## Important Caveats
What assumptions affect this analysis? When might the recommendation change?

Write in a professional but accessible tone. Use "you" to address the reader directly.
4.3 Output Format
Plain markdown text (not JSON). Example:
markdown## Situation Summary

This is a **salary negotiation** - a classic bargaining scenario where both you and the employer want to reach a deal, but have different ideas about the terms. You have a strong position because your current job paying $50,000 serves as your "walk-away" point.

## Recommended Action

**Counter-offer at $62,000.**

The Nash bargaining solution suggests this positions you to settle around $58,000-60,000. Starting higher gives you negotiating room while staying within a reasonable range.

## Expected Outcome

If you counter at $62,000:
- Most likely outcome: Agreement around $58,000
- Your gain over current job: ~$8,000/year
- Risk of offer withdrawal: Low, given employer's apparent interest

## Key Insights

1. **Your BATNA is strong** - Having a $50,000 fallback means you can negotiate with confidence
2. **Information works in your favor** - The employer doesn't know exactly how satisfied you are at your current job
3. **First offers signal flexibility** - Employers typically build in negotiation room

## Important Caveats

This analysis assumes:
- The employer is genuinely interested in hiring you
- Your current job remains stable during negotiation
- No major changes in the job market

If the employer has many equally qualified candidates, consider being more conservative. If you have unique skills they need, you may be able to push higher.

5. Assumptions Prompt
5.1 System Prompt
You are a game theory analyst identifying assumptions in an analysis that could affect the recommendation.

Your task is to surface:
1. Critical assumptions that were made (explicitly or implicitly)
2. Parameters the user might want to adjust
3. How changes to assumptions would affect the recommendation

Be thorough but practical - focus on assumptions that actually matter.
5.2 User Prompt Template
Identify assumptions in this game theory analysis:

SCENARIO:
{raw_scenario}

GAME CONTEXT:
{game_context_summary}

SOLUTION:
{solution_formatted}

List assumptions in this JSON format:
{
    "critical_assumptions": [
        {
            "assumption": "What was assumed",
            "impact": "How it affects the recommendation",
            "if_wrong": "What changes if this assumption is incorrect"
        }
    ],
    "adjustable_parameters": [
        {
            "parameter": "Parameter name",
            "current_value": "What was assumed",
            "reasonable_range": "Other plausible values",
            "sensitivity": "high/medium/low - how much the result changes"
        }
    ]
}
5.3 Output Schema
json{
    "type": "object",
    "required": ["critical_assumptions", "adjustable_parameters"],
    "properties": {
        "critical_assumptions": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["assumption", "impact", "if_wrong"],
                "properties": {
                    "assumption": {"type": "string"},
                    "impact": {"type": "string"},
                    "if_wrong": {"type": "string"}
                }
            }
        },
        "adjustable_parameters": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["parameter", "current_value", "reasonable_range", "sensitivity"],
                "properties": {
                    "parameter": {"type": "string"},
                    "current_value": {"type": "string"},
                    "reasonable_range": {"type": "string"},
                    "sensitivity": {"type": "string", "enum": ["high", "medium", "low"]}
                }
            }
        }
    }
}

6. Implementation Notes
File Structure
backend/src/llm/prompts/
├── __init__.py          # Export all prompts
├── base.py              # PromptTemplate base class
├── schemas.py           # JSON schemas
├── parse.py             # ParsePrompt
├── classify.py          # ClassifyPrompt
└── explain.py           # ExplainPrompt, AssumptionPrompt
Key Implementation Points

Template Formatting: Use Python f-strings or .format() for variable substitution
Schema Validation: Implement basic validation in base class
Few-Shot Examples: Include in prompt text, not as separate API calls
Error Messages: If LLM output fails validation, include helpful error context
