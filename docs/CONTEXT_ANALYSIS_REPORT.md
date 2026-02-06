# Wraith: Context Analysis & Management Report (v2.0)

**Date:** 2026-02-05  
**Scope:** Final analysis of LLM context limits, efficiency strategies, and user guidance for the Wraith game-theory engine.

---

## 1. Model Specific Context Analysis

This analysis distinguishes between **Theoretical Maximums** (advertised by providers), **Practical Ceilings** (where reasoning remains reliable), and **Wraith Safe Limits** (where JSON extraction and game logic are most consistent).

| Model | Theoretical Max | Practical Ceiling | Wraith Safe Limit | Rationale |
|-------|-----------------|-------------------|-------------------|-----------|
| **Qwen/Qwen2.5-7B-Instruct** | 128,000 | 32,768 | **8,192** | Small models lose instruction-following quality (JSON) beyond 8k tokens. |
| **Qwen/Qwen2.5-72B-Instruct** | 128,000 | 64,000 | **32,768** | Robust reasoning but becomes slower and prone to "lost-in-the-middle" effects. |
| **meta-llama/Llama-3.3-70B-Instruct** | 128,000 | 64,000 | **32,768** | Optimized for speed; performance is extremely consistent up to 32k. |
| **meta-llama/Meta-Llama-3-8B-Instruct** | 8,192 | 6,144 | **4,096** | Original Llama 3 architecture. Severe quality drop near the 8k boundary. |

### 1.1 Context Performance Degradation
- **JSON Sensitivity:** Structured output (JSON) is the first capability to fail as context fills.
- **Minimax Reasoning:** Complex mathematical relationships (e.g. "If A does X and B does Y, result is Z") degrade faster than simple text recall.
- **Quantization Factor:** Since many serverless providers use 4-bit or 8-bit quantization, effective context is further reduced by ~20% compared to full-precision FP16.

---

## 2. Context Efficiency Strategy

### 2.1 Priority Preservation Matrix
When context limits are approached, the system must prioritize data preservation in this order:

| Priority | Data Category | Handling Strategy |
|----------|---------------|-------------------|
| **P0 (Critical)** | Payoff Matrix / Values | NEVER truncate or summarize. Preserve exact numbers. |
| **P0 (Critical)** | Player Count & Actions | Preserve exact lists. Truncate descriptions, not names/actions. |
| **P1 (High)** | Game Timing (Sim/Seq) | Convert to standardized flags (e.g. `timing: sequential`). |
| **P1 (High)** | Information Type | Convert to standardized flags (e.g. `info: complete`). |
| **P2 (Medium)** | User Raw Scenario | Summarize to <500 words if exceeding limit. |
| **P3 (Low)** | Power Dynamics / Fluff | Drop if context > 70% of safe limit. |

### 2.2 Truncation & Summarization Rules
1. **Scenario Truncation:** If the raw user scenario exceeds 1,500 tokens, the system will pass it through a "Pre-Parse Summarizer" using the emergency model (Llama-3-8B) to extract key entities before full analysis.
2. **Standardization:** Convert verbose payoff descriptions into a compact tuple format: `(Player1Action, Player2Action) -> [P1Value, P2Value]`.
3. **Empty Field Stripping:** Remove null or optional fields (e.g., `constraints: []`) from the prompt to save overhead.

---

## 3. User Guidance Design

To ensure the best results from the active model (Qwen-7B), users should follow these "Decision Architecture" rules:

### 3.1 Scenario Description Rules
- **Be Explicit on Numbers:** Instead of "A earns a lot more than B", use "A gets 10, B gets 2".
- **Limit Complexity:**
    - **Players:** 2 to 5 (Optimal: 2).
    - **Actions:** 2 to 6 per player.
- **Define the Sequence:** Clearly state if players act at the same time or if one follows the other.
- **Avoid Ambiguity:** Don't describe long backstories that don't affect the payoff matrix.

### 3.2 Size Range Recommendations

| Scenario Complexity | Word Count | Expected Accuracy |
|---------------------|------------|-------------------|
| **Simple** (2x2 Matrix) | 50–150 words | >98% |
| **Moderate** (Sequential, 3 players) | 150–400 words | >90% |
| **Complex** (Bargaining/Auction) | 400–800 words | >85% (Requires Qwen-72B) |
| **Extreme** (Coalition/Repeated) | >800 words | Risk of misclassification |

---

## 4. Context Control Strategy (Implementation)

The `HuggingFaceClient` and `LLMService` will implement the following safety gates:

1. **Gate 1: Token Counting (Client-Side)**
   - Estimate tokens using `len(text) / 4`. 
   - If estimated tokens > `model.safe_limit * 0.9`, trigger summarization.

2. **Gate 2: Dynamic Budgeting**
   - **Parse Prompt:** Max 2,000 tokens input.
   - **Explanation Prompt:** Max 3,000 tokens (includes analysis result).
   - **JSON Schema:** Keep schemas lean; use Pydantic `schema_json()` with minimal descriptions.

3. **Gate 3: Model-Aware Prompting**
   - For **Llama-3-8B**, use shorter system instructions and fewer-shot examples to leave room for the user scenario.
   - For **Qwen-72B**, use detailed few-shot examples to maximize reasoning depth.

---

## 5. Practical Examples

### Example 1: Efficient Input (Recommended)
> "Two companies, TechA and TechB, are deciding whether to lower prices. If both lower, both earn 2M. If neither lowers, both earn 5M. If only one lowers, the lowerer earns 8M and the other earns 1M. They act simultaneously."

**Analysis:** ~60 tokens. Perfectly preserved. High confidence.

### Example 2: Inefficient Input (Truncation Risk)
> [Long 2,000-word history of the silicon valley price wars, character bios for both CEOs, description of office buildings...] "...so they are deciding on prices. TechA gets 8M if they lower and B doesn't..."

**Analysis:** System will trigger summarization to strip history/bios and focus only on the final paragraph.

---

**This document serves as the single source of truth for Wraith context handling and aligns with the 2026-02-05 model registry.**
