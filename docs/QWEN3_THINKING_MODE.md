# Qwen3 Thinking Mode: Explanation and Use in the Wraith Pipeline

## 1. What Is Qwen3 Thinking Mode?

Qwen3 supports two modes in a single model:

- **Thinking mode**: The model first produces a reasoning trace inside `<think>...</think>` tags, then produces the final answer after the closing tag.
- **Non-thinking mode**: The model responds directly with no internal reasoning trace.

You control which mode is used per request via:

- **In prompts**: `/think` to enable thinking, `/no_think` to disable it.
- **In code** (when using the official Qwen API): `enable_thinking=True/False`.

When thinking is ON, the model is trained to output something like:

```
<think>
First I need to identify the players from the scenario. The text mentions "our company" and "our main competitor", so there are two players. Next, I should list the actions: each can keep prices high or cut prices. The payoffs are given explicitly: both high -> 5M each; one cuts -> 8M for cutter, 1M for other; both cut -> 2M each. So the structure is a 2x2 simultaneous game with complete information.
</think>
{"raw_scenario": "Our company and our main competitor...", "players": [...]}
```

So the response has two parts in order:

1. **Thinking block**: Optional `<think>...</think>` with chain-of-thought (reasoning, clarification, step-by-step analysis). This is for the model’s “internal” reasoning and can be long.
2. **Answer block**: The actual response (in our case we want this to be JSON).

The model uses a “thinking budget”: it can spend up to a certain number of tokens on the thinking section. That improves reasoning quality but uses tokens that could otherwise go to the final answer. If the budget or total max_tokens is small, the model might output a long `<think>` block and then have no (or few) tokens left for the JSON, which led to “No valid JSON found” when we stripped the thinking and got empty text.

---

## 2. How Thinking Mode Caused the Parsing Error

Our pipeline asks the model for **only** valid JSON (no markdown, no prose). We do:

1. Send a prompt that says “respond with ONLY valid JSON” and we use `/no_think` in the user message to try to disable thinking.
2. After the model responds, we strip any `<think>...</think>` and then parse JSON from the remainder.

What went wrong:

- For some requests the model still used thinking (e.g. it ignored or underweighted `/no_think`, or the build we use behaves differently).
- It wrote a long `<think>...</think>` block and then either:
  - Hit max_tokens before writing any JSON, or
  - Wrote very little after the closing `</think>`.
- After stripping the thinking block, the remaining text was empty or had no `{`.
- `_extract_json` then raised “No valid JSON found: line 1 column 1 (char 0)” because there was no JSON to parse.

So the issue was not “thinking mode is bad,” but that we were:

- Asking for **only** JSON and discarding the thinking part, and
- Not reserving enough tokens (or not reliably disabling thinking) so that the answer part always contained the full JSON.

The fixes we applied (stronger “no thinking” in system prompt, lower temperature, higher max_tokens, better extraction and logging) make the single-call “JSON only” path more reliable. Below we describe how we could instead **use** thinking on purpose in a two-phase design.

---

## 3. Two Phases in Our Pipeline: Parse vs Classification

In the analyzer, “parsing” and “classification” are **two sequential steps**:

**Phase 1 – Parsing (context extraction)**  
- **Input**: Raw scenario text (natural language).  
- **Process**: `llm.parse_scenario(scenario)` → one LLM call that returns a **GameContext** (players, actions, payoffs, timing, information, etc.).  
- **Output**: Structured `GameContext` (we currently demand JSON that matches a fixed schema).

**Phase 2 – Classification**  
- **Input**: The **parsed** `GameContext` (no longer raw text).  
- **Process**: First rule-based classification; if confidence is below a threshold, we call `llm.disambiguate_classification(context, candidates)` to pick among candidate game types.  
- **Output**: Game type (e.g. prisoner’s dilemma, bargaining), confidence, reasoning.

So:

- **Parsing** = turn natural language into a structured game-theory context (one structured representation).  
- **Context understanding** in the narrow sense is what the model does *inside* parsing (understanding who the players are, what the actions and payoffs are, etc.). We do not currently have a separate “context understanding” step; it’s embedded in the single parse call.  
- **Classification** = decide what kind of game that context is; it runs **after** parsing and uses the parsed context.

So “two phases” can mean:

- **A)** The two steps we already have: (1) Parse scenario → GameContext, (2) Classify GameContext → game type.  
- **B)** A possible redesign inside parsing: (1) “Understanding” phase with thinking allowed, (2) “Structured output” phase with thinking off and strict JSON.

---

## 4. How We Could Utilize Thinking Mode (Two-Phase Parsing + Context Understanding)

We could explicitly split the **parsing** step into two sub-phases and use thinking only in the first.

**Phase A – Context understanding (thinking allowed)**  
- **Goal**: Let the model reason about the scenario in natural language (players, actions, payoffs, timing, ambiguities).  
- **Prompt**: Ask for a reasoning trace and a summary, and use `/think` so the model uses `<think>...</think>`.  
- **Output**: We keep the **full** response: both the `<think>` content and the text after it. We do **not** require JSON here.  
- **Use**: The thinking block gives us interpretable “context understanding.” The text after `</think>` could be a short summary or bullet points. We can log it, show it in the UI, or feed a condensed version into the next step.

**Phase B – Structured extraction (no thinking, JSON only)**  
- **Goal**: Produce the exact **GameContext** JSON required by our schema.  
- **Input**: Original scenario + optionally a short summary or key points from Phase A (to focus the model).  
- **Prompt**: Explicit “output ONLY valid JSON,” `/no_think`, and the schema.  
- **Output**: Only the JSON; we strip any accidental thinking and run `_extract_json` as today.

So:

- **Thinking** is used where we want reasoning and context understanding (Phase A).  
- **No-thinking** is used where we need strict, parseable JSON (Phase B).

The two phases are in sequence: A then B. We are not changing the existing “Parse then Classify” order; we are refining the **internal** design of the Parse step into “understand (with thinking)” then “extract (JSON, no thinking).”

Example flow:

1. User: “Our company and our main competitor are both deciding on prices…”
2. **Phase A (thinking ON)**  
   - Prompt includes something like: “Reason about this scenario: who are the players, what are their actions and payoffs, what is the timing and information? Use your reasoning, then give a short summary.”  
   - Model output (conceptually):
     - `<think>` … two players (our company, competitor); actions: keep high / cut; payoffs 5M/5M, 8M/1M, 1M/8M, 2M/2M; simultaneous; complete information … `</think>`
     - “Two-player simultaneous game. Actions: keep high, cut. Payoffs: (high,high)=5M each; (cut,high)=8M vs 1M; (high,cut)=1M vs 8M; (cut,cut)=2M each.”
3. **Phase B (no_think, JSON only)**  
   - Prompt: “Using the scenario (and optionally the summary above), output ONLY valid JSON matching this schema: …” plus schema.  
   - Model output: `{"raw_scenario": "...", "players": [...], "actions": {...}, "payoffs": [...], ...}`  
4. We parse that JSON into `GameContext` and then run **classification** as we do today (rule-based + optional disambiguation).

So “parsing” and “context understanding” in this design are two sub-steps in sequence: first understand (with thinking), then extract (JSON only). Classification remains the separate step that runs after parsing.

---

## 5. Examples Demonstrating Thinking Mode

**Example 1: Thinking ON (model outputs reasoning then answer)**

User prompt:  
“What game structure is this: two firms set prices; if both high they earn 5 each, if one cuts they get 8 and the other 1, if both cut they get 2 each. Reply in one sentence.”

With `/think` (or thinking enabled), the model might output:

```
<think>
This is a classic 2x2 simultaneous game. Two players (firms), two actions each (high/cut). Payoffs: (high, high) = (5,5), (cut, high) = (8,1), (high, cut) = (1,8), (cut, cut) = (2,2). That is a prisoner's dilemma structure: mutual defection (cut, cut) is the Nash equilibrium but (high, high) is the Pareto-better outcome.
</think>
This is a two-player simultaneous game (prisoner's dilemma structure) with payoffs (5,5), (8,1), (1,8), and (2,2).
```

We would strip the `<think>...</think>` part and use only the final sentence if we want a short answer. If we want to utilize thinking, we keep and use the thinking content (e.g. for UI or logging).

**Example 2: No thinking (direct answer, good for JSON)**

Same scenario, but we ask for “ONLY valid JSON” and use `/no_think`. The model should output something like:

```json
{"raw_scenario": "Two firms set prices...", "players": [{"id": "player_1", "label": "Firm 1", "role": ""}, {"id": "player_2", "label": "Firm 2", "role": ""}], "actions": {"player_1": ["High", "Cut"], "player_2": ["High", "Cut"]}, "payoffs": [...], "timing": "simultaneous", "information": "complete", ...}
```

No `<think>` block; we can pass this directly to `_extract_json`.

**Example 3: Why we had “empty” JSON when thinking was on**

With thinking ON and a tight token limit, the model might output only:

```
<think>
The scenario describes two companies... [many lines of reasoning] ... so we have two players, simultaneous moves, and the payoff matrix is ...
</think>
```

Then the stream stops (max_tokens or EOS). After stripping `<think>...</think>` we have an empty string → “No valid JSON found” at position 0. So the fix is either to disable thinking for that call (what we did) or to allow more tokens and/or use a two-phase design where we only ask for JSON in the second, no-think call.

---

## 6. Summary

- **Thinking mode**: Qwen3 can output `<think>...</think>` reasoning before the real answer. `/think` and `/no_think` (or API flags) control it. Thinking improves reasoning but uses tokens and can leave no room for JSON if we ask for one long answer.
- **Our error**: We asked for only JSON and stripped thinking; sometimes the model still thought and used all tokens, so the part after `</think>` was empty → JSON parse error.
- **Current fix**: Stronger “no thinking” and “JSON only” in system prompt, lower temperature, higher max_tokens, and better extraction/logging so the single-call parse is stable.
- **Two phases in the pipeline**: (1) Parse scenario → GameContext, (2) Classify GameContext → game type. They are already two sequential processes. “Context understanding” is currently inside the single parse call.
- **Utilizing thinking**: We could split parsing into (A) context-understanding phase (thinking ON, free-form or summary output) and (B) structured-extraction phase (/no_think, JSON only), then keep classification as is. That would let us use and show the model’s reasoning while still guaranteeing a clean JSON GameContext for the rest of the pipeline.
