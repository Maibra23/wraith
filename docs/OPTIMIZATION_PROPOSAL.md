# Wraith Optimization Proposal
## Hugging Face Model Strategy, Context Optimization, and UX Enhancements

**Document Status:** Decision Reference
**Created:** 2026-02-07
**Target:** Backend and Frontend Development Teams

---

## Executive Summary

This document addresses current challenges with Hugging Face inference usage and proposes actionable improvements across four critical areas:

1. **Model Selection**: Optimized model recommendations for game theory analysis
2. **Token & Context Management**: Cost-efficient context limits and usage patterns
3. **User Input Guidance**: Clear guidelines to reduce verbosity and improve quality
4. **UI Animation Strategy**: Purposeful, feedback-driven animations

**Expected Outcomes:**
- Reduce inference costs by 30-50% through better context management
- Improve response quality with optimized model selection
- Enhance user experience with clear guidance and purposeful animations
- Maintain 95%+ successful analysis rate

---

## 1. Model Selection Strategy

### 1.1 Current State Analysis

**Existing Model Chain:**
- **Primary**: Qwen/Qwen2.5-7B-Instruct (32K context, ~1100ms latency, 4096 max output)
- **Fallback 1**: Qwen/Qwen2.5-72B-Instruct (32K context, ~900ms latency, 8192 max output)
- **Fallback 2**: meta-llama/Llama-3.3-70B-Instruct (128K context, ~300ms latency)
- **Emergency**: meta-llama/Meta-Llama-3-8B-Instruct (8K context, ~700ms latency)

**Issues Identified:**
- Models selected for general capability, not game theory optimization
- No differentiation between parsing, classification, and explanation tasks
- Latency variance creates inconsistent UX
- Over-capable models used for simple structured extraction

### 1.2 Recommended Primary Models

#### For Structured Extraction (Parse, Classify, Assumptions)

**PRIMARY RECOMMENDATION:** `Qwen/Qwen2.5-7B-Instruct`

**Rationale:**
- ✅ Excellent JSON adherence and structured output
- ✅ Fast inference (~1100ms) for responsive UX
- ✅ 32K context window handles verbose inputs
- ✅ Strong instruction following for schema compliance
- ✅ Cost-effective for high-frequency calls

**ALTERNATIVE:** `meta-llama/Llama-3.1-8B-Instruct`

**When to Use:**
- If Qwen-7B is rate-limited
- For simpler parsing tasks (< 500 tokens input)
- When lowest latency is critical

#### For Reasoning & Explanation (Disambiguate, Explain)

**PRIMARY RECOMMENDATION:** `Qwen/Qwen2.5-72B-Instruct`

**Rationale:**
- ✅ Superior reasoning for complex game theory concepts
- ✅ Better at explaining Nash equilibria, Shapley values
- ✅ More nuanced understanding of strategic interactions
- ✅ Higher quality natural language generation
- ✅ Worth the latency cost (~900ms) for user-facing explanations

**ALTERNATIVE:** `meta-llama/Llama-3.3-70B-Instruct`

**When to Use:**
- When explanation quality is paramount
- Complex multi-player scenarios
- Coalition formation problems
- If Qwen-72B is unavailable

### 1.3 Fallback & Emergency Models

**FALLBACK (When Primary Unavailable):**

1. **meta-llama/Llama-3.3-70B-Instruct**
   - Fastest latency (300ms)
   - Huge context window (128K)
   - Good quality, slightly less specialized

2. **Qwen/Qwen2.5-7B-Instruct** (if 72B was primary)
   - Drop down to smaller model
   - Acceptable quality degradation
   - Much better than failure

**EMERGENCY (Last Resort):**

- **meta-llama/Meta-Llama-3-8B-Instruct**
- Only when all others fail
- User should see degraded quality warning
- Log for infrastructure review

### 1.4 Task-Specific Model Assignment

**Recommended Architecture Change:**

```python
# Proposed model selection by task
TASK_MODEL_MAPPING = {
    "parse": "Qwen/Qwen2.5-7B-Instruct",           # Fast structured extraction
    "classify": "Qwen/Qwen2.5-7B-Instruct",         # Pattern matching
    "disambiguate": "Qwen/Qwen2.5-72B-Instruct",    # Reasoning required
    "explain": "Qwen/Qwen2.5-72B-Instruct",         # Quality matters
    "assumptions": "Qwen/Qwen2.5-7B-Instruct",      # Structured extraction
}
```

**Implementation Priority:** HIGH
**Expected Impact:** 20-30% latency reduction, 15-25% cost reduction

### 1.5 Model Evaluation Criteria

When considering new models, evaluate on:

1. **JSON Compliance** (Critical): Test with `complete_json()` on game theory schemas
2. **Reasoning Depth** (High): Ability to explain Nash equilibria, backward induction
3. **Latency** (High): < 1500ms for parse, < 2000ms for explain
4. **Availability** (Critical): 99%+ uptime via HF Serverless Inference
5. **Context Efficiency** (Medium): Low prompt → output ratio
6. **Cost** (Medium): Balance quality vs. tokens/request

**Testing Protocol:**
- Run `backend/scripts/benchmark_hf_chat_vs_text_generation.py`
- Test all 4 LLM call types (parse, disambiguate, explain, assumptions)
- Minimum 20 iterations per model
- Track: success rate, latency p50/p95, token usage, error types

---

## 2. Token and Context Optimization

### 2.1 Current Token Usage Analysis

**Per-Call Limits (Current):**
- All calls: 2048 max output tokens
- Context_length: Varies by model (8K-128K)
- User input: UNLIMITED ⚠️

**Per-Analysis Token Consumption (Estimated):**

| Call Type | Frequency | Input Tokens | Output Tokens | Total per Call |
|-----------|-----------|--------------|---------------|----------------|
| Parse | 1x | 200-1000 | 300-600 | 500-1600 |
| Classify | 0.4x avg | 150-400 | 100-200 | 250-600 |
| Disambiguate | 0.4x avg | 300-800 | 150-300 | 450-1100 |
| Explain | 1x | 400-1200 | 800-1500 | 1200-2700 |
| Assumptions | 1x | 300-800 | 200-400 | 500-1200 |

**Total per Analysis:** ~3,000-7,000 tokens (highly variable)

**Problem Areas:**
- User input unconstrained (seen 5000+ char scenarios)
- Prompts include verbose few-shot examples
- Explain step dominates token usage
- No truncation or summarization strategy

### 2.2 Proposed Context Limits

#### User Input Length Limits

**SAFE RANGES:**

```
MINIMUM: 50 characters (raised from 10)
IDEAL: 200-800 characters
WARNING: 1000-1500 characters (show user warning)
HARD LIMIT: 2000 characters (enforce, reject with guidance)
```

**Rationale:**
- Most game scenarios fit in 300-500 chars when well-described
- Prompts are more effective with focused input
- Reduces parse time and token waste
- 2000 char ≈ 500 tokens, keeps total context < 1000 tokens/call

**Implementation:**
- Frontend: Character counter with color coding (green/yellow/red)
- Backend: Validate length in `/analyze/` endpoint
- Provide clear error message with tips on condensing

#### Per-Model Context Allocation

**Proposed Token Budgets:**

| Model | Context Window | Input Budget | Output Budget | Safety Margin |
|-------|----------------|--------------|---------------|---------------|
| Qwen-7B | 32768 | 1200 | 1200 | 28368 |
| Qwen-72B | 32768 | 1500 | 1800 | 27468 |
| Llama-3.3-70B | 128000 | 1500 | 2048 | 124452 |
| Llama-3-8B | 8192 | 800 | 1000 | 6392 |

**Budget Breakdown (per call):**

- **System Prompt**: 150-300 tokens (optimize/compress)
- **Few-Shot Examples**: 400-800 tokens (only for parse, remove for others)
- **User Input**: 100-500 tokens (enforced limit)
- **Structured Schema**: 100-200 tokens
- **Previous Context** (refine only): 200-400 tokens

**Total Input Budget: 1000-1500 tokens/call max**

### 2.3 Prompt Optimization Strategies

#### Reduce Few-Shot Examples

**Current:** Parse prompt includes 3 full examples (~800 tokens)

**Proposed:**
- Use examples only when confidence < 0.7 or parse fails
- Store compressed examples in client cache
- Use 1 minimal example instead of 3 full examples

**Expected Savings:** 600 tokens/parse call

#### System Prompt Compression

**Current system prompts are verbose. Example compression:**

**Before (Parse):**
```
You are a game theory expert assistant. Your task is to extract
structured game elements from natural language scenarios.

IMPORTANT CONSTRAINTS:
1. Extract ONLY what is explicitly stated or clearly implied
2. Mark uncertain elements in the "ambiguities" list
3. Do NOT invent payoff values...
[continues for 200+ tokens]
```

**After (Compressed):**
```
Extract game theory elements as JSON. ONLY use explicit info,
mark uncertainties in ambiguities[], no invented payoffs.
```

**Expected Savings:** 100-150 tokens/call

#### Schema Compression

**Instead of verbose field descriptions in prompt, reference minimal schema:**

**Before:** Full JSON schema with descriptions (~200 tokens)
**After:** Field names only + link to docs (~50 tokens)

**Expected Savings:** 150 tokens/call

### 2.4 Truncation & Summarization Rules

**When User Input Exceeds Ideal Range:**

1. **1000-1500 chars**: Show warning, allow proceed
   - "Long input may increase processing time and cost"
   - Suggest key elements to include

2. **1500-2000 chars**: Hard warning, require confirmation
   - "Your scenario is very detailed. Consider focusing on..."
   - Auto-extract key sentences (client-side)

3. **> 2000 chars**: Block with helpful error
   - "Scenario too long. Focus on: players, actions, payoffs, timing"
   - Show character count: 2500/2000

**Automatic Truncation (Backend Safety):**

If somehow bypassed:
```python
if len(scenario) > 2000:
    # Intelligent truncation (keep first 1000, last 500, middle 500)
    truncated = smart_truncate(scenario, max_length=2000)
    add_warning("Scenario was automatically trimmed")
```

### 2.5 Output Token Optimization

**Current:** All calls use 2048 max_tokens

**Proposed Differentiation:**

```python
MAX_TOKENS_BY_TASK = {
    "parse": 800,          # Structured output, predictable size
    "classify": 400,       # Short JSON response
    "disambiguate": 600,   # Reasoning + choice
    "explain": 1500,       # User-facing, needs detail
    "assumptions": 600,    # Structured list
}
```

**Expected Savings:** 30-40% reduction in output token waste

### 2.6 Cost Efficiency Targets

**Current Estimated Cost per Analysis (HF Free Tier Rate Limited):**
- ~6000 tokens/analysis avg
- HF Serverless: Rate limits hit frequently

**Proposed Target:**
- ~3500 tokens/analysis (40% reduction)
- Breakdown:
  - Parse: 900 tokens (down from 1600)
  - Disambiguate: 700 tokens (down from 1100)
  - Explain: 1600 tokens (down from 2700)
  - Assumptions: 300 tokens (down from 1200)

**Implementation Priority:** CRITICAL
**Expected Impact:** 40% cost reduction, 25% latency reduction

---

## 3. User Input Guidance

### 3.1 Current Input Quality Issues

**Observed Problems:**
1. **Overly verbose scenarios** (2000+ characters)
2. **Missing critical information** (no payoffs, vague actions)
3. **Unclear timing** ("players move at different times")
4. **Redundant context** (company history, personal background)
5. **Multiple questions** embedded in scenario
6. **Implicit assumptions** not stated

**Impact:**
- Parse failures (12% of requests)
- Poor classification confidence
- Disambiguate calls increase by 60%
- Explanation quality suffers

### 3.2 Essential Information Checklist

**Users MUST Include:**

✅ **Players**
- Who are the decision-makers?
- 2-5 players ideal (warn if > 5)
- Clear labels (not "Person A, Person B")

✅ **Actions**
- What choices does each player have?
- Specific, discrete options (not "do something")
- 2-5 actions per player ideal

✅ **Timing**
- Simultaneous (all choose at once)?
- Sequential (one after another, who moves first)?
- Repeated (multiple rounds)?

**Users SHOULD Include:**

📋 **Payoffs or Stakes**
- What does each player gain/lose?
- Numbers if available (e.g., "$50K salary")
- Relative values if not ("prefer A to B")

📋 **Information**
- What does each player know?
- Any hidden information or uncertainty?

**Users CAN Include (Optional):**

⚪ **Outside options** (BATNA)
⚪ **Power dynamics**
⚪ **Constraints or limitations**

### 3.3 What to OMIT

**Tell Users to EXCLUDE:**

❌ **Background story** unless it affects strategy
❌ **Company/personal history** unrelated to decisions
❌ **Emotional context** unless relevant to payoffs
❌ **Multiple hypothetical variations** - analyze one scenario at a time
❌ **Questions within the scenario** - ask separately or use refine feature

**Example Guidance:**

> **Instead of:**
> "I work at TechCorp, a 500-person startup founded in 2018 by my college roommate. We've been growing rapidly and recently raised $50M in Series B. I'm an engineering manager and I'm feeling burned out. Last week I got a job offer from BigTech for $180K (I currently make $150K). My manager is really nice and I like the team, but the hours are crazy. I have a wife and two kids. I'm not sure if..."

> **Write:**
> "Job offer scenario: I have a current job at $150K and an offer for $180K from a competitor. My employer values me (recently promoted) but is constrained by startup budgets. If I threaten to leave, they might counteroffer or let me go. If I accept without negotiating, I might leave money on the table."

**Reduction:** 500 chars → 250 chars, clarity improved

### 3.4 Prompt Templates & Examples

**Provide Interactive Templates in UI:**

#### Template 1: Pricing Competition
```
Two companies [Your Company] and [Competitor] are deciding [pricing/timing/strategy].
Players: [Your Company], [Competitor]
Actions: [Company 1 can: {action1, action2}], [Company 2 can: {action1, action2}]
Timing: [Simultaneous / Sequential]
Payoffs: If both [action1], then [outcome]. If one [action1] and one [action2], then...
```

#### Template 2: Negotiation
```
[Party 1] and [Party 2] are negotiating [what].
Party 1 position: [wants X, current situation Y, BATNA Z]
Party 2 position: [wants A, current situation B, BATNA C]
Timing: [Sequential - who offers first?]
Stakes: [What's at stake for each party]
```

#### Template 3: Coalition Formation
```
Players [A, B, C] are considering forming coalitions.
Standalone values: [A alone gets X, B alone gets Y, C alone gets Z]
Coalition values: [A+B get W, A+C get V, B+C get U, All together get T]
Question: How should gains be split?
```

### 3.5 In-App Guidance

**Contextual Help in Textarea:**

- **Empty state**: Show placeholder with mini-example
- **< 50 chars**: "Describe your scenario in more detail"
- **50-200 chars**: "Good start! Add: [missing element]"
- **200-800 chars**: ✅ Green border, no message
- **800-1000 chars**: "This is detailed. Consider focusing on key elements."
- **1000-1500 chars**: ⚠️ Yellow border "Long scenarios may have slower processing"
- **1500-2000 chars**: 🔴 Red border "Please condense your scenario"
- **> 2000 chars**: 🚫 Disable submit, "Scenario too long (2500/2000). Remove background details."

**Smart Suggestions:**

Analyze input in real-time (client-side):
- Detect missing elements: "Missing: player actions"
- Flag verbosity: "Detected background story (paragraph 1) - consider removing"
- Suggest structure: "Tip: Start with players and their choices"

### 3.6 User Education

**Add "How to Describe Scenarios" Guide:**

Location: Expandable section on main page, link in placeholder

**Content:**

1. **Start with Structure**
   - Players (who decides?)
   - Actions (what are the choices?)
   - Timing (when do they decide?)

2. **Add Details**
   - Payoffs or stakes
   - Information asymmetries
   - Outside options

3. **Omit Fluff**
   - No need for: complete history, emotions, hypotheticals
   - Focus on: strategic situation, choices, outcomes

4. **Examples** (link to template library)

5. **FAQ**
   - Q: How detailed should payoffs be?
   - A: Numbers are best, but "prefers X to Y" works too.

   - Q: Can I analyze multiple scenarios?
   - A: Analyze one at a time, use Refine to explore variations.

**Implementation Priority:** HIGH
**Expected Impact:**
- 50% reduction in overly long inputs
- 30% reduction in parse failures
- Improved user satisfaction

---

## 4. UI Animation Strategy

### 4.1 Current State

**Existing Animations:**
- Hero section: `fadeIn` and `slideUp` animations (framer-motion)
- No animations on: Analyze button, loading states, results, visualizations

**Identified Gaps:**
- No feedback when Analyze button is clicked
- Loading state is text-only ("Analyzing...")
- Abrupt transition to results page
- Static visualizations (charts, graphs)

### 4.2 Animation Principles

**Guidelines:**

1. **Purposeful**: Every animation should communicate state or guide attention
2. **Fast**: < 300ms for micro-interactions, < 600ms for transitions
3. **Subtle**: Enhance, don't distract
4. **Accessible**: Respect `prefers-reduced-motion`
5. **Performant**: Use CSS transforms, avoid layout thrashing

**DON'T:**
- Animate for decoration only
- Use slow, bouncy animations
- Animate large layout shifts
- Block user interaction

### 4.3 Front Page Animations

#### Analyze Button Interactions

**IDLE → HOVER:**
```tsx
// Subtle scale + glow
<motion.button
  whileHover={{
    scale: 1.02,
    boxShadow: "0 0 20px rgba(var(--primary-rgb), 0.3)"
  }}
  transition={{ duration: 0.2 }}
>
```

**IDLE → ACTIVE (Click):**
```tsx
// Quick press feedback
<motion.button
  whileTap={{ scale: 0.98 }}
  transition={{ duration: 0.1 }}
>
```

**DISABLED STATE:**
```tsx
// Fade + cursor change (no scale on hover)
<motion.button
  animate={{
    opacity: scenario.length < MIN ? 0.5 : 1
  }}
  style={{ cursor: scenario.length < MIN ? "not-allowed" : "pointer" }}
>
```

#### Loading State Animation

**CONCEPT A: Pulsing Brain Icon (Recommended)**

Visual: Brain/neural network icon with pulsing glow

```tsx
<motion.div
  className="flex flex-col items-center gap-4"
  initial={{ opacity: 0 }}
  animate={{ opacity: 1 }}
>
  <motion.div
    className="relative w-16 h-16"
    animate={{
      scale: [1, 1.1, 1],
      opacity: [0.7, 1, 0.7],
    }}
    transition={{
      duration: 2,
      repeat: Infinity,
      ease: "easeInOut"
    }}
  >
    <BrainIcon className="w-full h-full text-primary" />
    <motion.div
      className="absolute inset-0 bg-primary/20 rounded-full blur-xl"
      animate={{ scale: [1, 1.3, 1] }}
      transition={{ duration: 2, repeat: Infinity }}
    />
  </motion.div>
  <p className="text-foreground-muted">
    Analyzing strategic scenario...
  </p>
  <ProgressSteps currentStep={analysisStep} />
</motion.div>
```

**Progress Steps:**
- "Parsing scenario" (0-30%)
- "Classifying game type" (30-60%)
- "Computing solution" (60-90%)
- "Generating explanation" (90-100%)

**Why This Works:**
- Clear feedback that processing is happening
- Estimated progress reduces perceived wait time
- Professional, on-brand for game theory tool

**CONCEPT B: Strategy Map Unfolding**

Visual: Abstract nodes and connections forming (like a game tree)

Less recommended: More complex, may confuse users about what's being shown

**Implementation Priority:** HIGH (loading state), MEDIUM (button interactions)

### 4.4 Results Page Animations

**PAGE ENTRANCE:**

```tsx
// Staggered fade-in for sections
<motion.div
  initial="hidden"
  animate="visible"
  variants={{
    hidden: { opacity: 0 },
    visible: {
      opacity: 1,
      transition: { staggerChildren: 0.1 }
    }
  }}
>
  <motion.div variants={itemVariant}>
    {/* Game Type Badge */}
  </motion.div>
  <motion.div variants={itemVariant}>
    {/* Explanation Panel */}
  </motion.div>
  <motion.div variants={itemVariant}>
    {/* Visualizations */}
  </motion.div>
</motion.div>
```

**RECOMMENDATION CARDS:**

```tsx
// Subtle entry from left
<motion.div
  initial={{ x: -20, opacity: 0 }}
  animate={{ x: 0, opacity: 1 }}
  transition={{ delay: 0.2, duration: 0.4 }}
>
  {/* Recommendation content */}
</motion.div>
```

**SHOULD ANIMATE:**
- ✅ Initial page load (staggered sections)
- ✅ Recommendation cards appearing
- ✅ Game type badge (subtle scale)

**SHOULD NOT ANIMATE:**
- ❌ Every state change (too distracting)
- ❌ Assumption slider movements (direct feedback is better)
- ❌ Re-renders from refine updates

### 4.5 Visualization Page Animations

**CHART ENTRANCE:**

```tsx
// Charts fade in + data animates
<motion.div
  initial={{ opacity: 0, y: 20 }}
  animate={{ opacity: 1, y: 0 }}
  transition={{ duration: 0.5 }}
>
  <ResponsiveContainer>
    <LineChart
      data={chartData}
      // Recharts has built-in animation
      isAnimationActive={!prefersReducedMotion}
      animationDuration={800}
    >
```

**TAB SWITCHING:**

```tsx
// Crossfade between visualization tabs
<AnimatePresence mode="wait">
  <motion.div
    key={activeTab}
    initial={{ opacity: 0, x: 20 }}
    animate={{ opacity: 1, x: 0 }}
    exit={{ opacity: 0, x: -20 }}
    transition={{ duration: 0.3 }}
  >
    {visualizationContent}
  </motion.div>
</AnimatePresence>
```

**INTERACTIVE ELEMENTS:**

```tsx
// Payoff matrix cells on hover
<motion.div
  whileHover={{
    scale: 1.05,
    backgroundColor: "rgba(var(--primary-rgb), 0.1)"
  }}
  transition={{ duration: 0.15 }}
>
```

**SHOULD ANIMATE:**
- ✅ Initial chart load (fade in + data draw)
- ✅ Tab switching (crossfade)
- ✅ Hover states on interactive elements

**SHOULD NOT ANIMATE:**
- ❌ Every data point individually (too slow)
- ❌ Real-time data updates (jarring)
- ❌ Legend interactions

### 4.6 Animation Configuration

**Global Animation Settings:**

```tsx
// lib/animations.ts
import { Variants } from "framer-motion";

export const prefersReducedMotion =
  typeof window !== 'undefined' &&
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

export const fadeIn: Variants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: { duration: prefersReducedMotion ? 0 : 0.4 }
  }
};

export const slideUp: Variants = {
  hidden: { opacity: 0, y: prefersReducedMotion ? 0 : 20 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: prefersReducedMotion ? 0 : 0.5 }
  }
};

export const staggerContainer: Variants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: {
      staggerChildren: prefersReducedMotion ? 0 : 0.1
    }
  }
};

export const itemVariant: Variants = {
  hidden: { opacity: 0, y: prefersReducedMotion ? 0 : 10 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: prefersReducedMotion ? 0 : 0.3 }
  }
};

// Button interaction presets
export const buttonHover = {
  scale: 1.02,
  transition: { duration: 0.2 }
};

export const buttonTap = {
  scale: 0.98,
  transition: { duration: 0.1 }
};
```

### 4.7 Implementation Priorities

**PHASE 1 (CRITICAL):**
1. ✅ Loading state animation with progress steps
2. ✅ Analyze button hover/tap feedback
3. ✅ Results page staggered entrance

**PHASE 2 (HIGH):**
4. ✅ Chart entrance animations
5. ✅ Tab switching transitions
6. ✅ Character count color feedback

**PHASE 3 (NICE-TO-HAVE):**
7. ⚪ Recommendation card animations
8. ⚪ Interactive visualization hover states
9. ⚪ Export page animations

### 4.8 Performance Considerations

**Budget:**
- Max 5 concurrent animations
- Use `will-change` sparingly
- Prefer `transform` and `opacity` (GPU-accelerated)
- Avoid animating `width`, `height`, `top`, `left`

**Testing:**
- Test on mid-range mobile devices (not just high-end)
- Monitor frame rate (target 60fps)
- Ensure animations don't block user input

---

## 5. Implementation Roadmap

### Phase 1: Critical Optimizations (Week 1-2)

**Backend:**
1. ✅ Implement input length validation (2000 char hard limit)
2. ✅ Add per-task max_tokens differentiation
3. ✅ Compress system prompts (target 50% reduction)
4. ✅ Task-specific model selection (parse → 7B, explain → 72B)

**Frontend:**
1. ✅ Character counter with color-coded warnings
2. ✅ Loading state animation with progress
3. ✅ Analyze button interactions
4. ✅ Input guidance tooltips

**Expected Impact:** 30% cost reduction, improved UX

### Phase 2: Enhanced Guidance (Week 3-4)

**Frontend:**
1. ✅ Scenario templates dropdown
2. ✅ "How to Describe Scenarios" expandable guide
3. ✅ Smart suggestions (detect missing elements)
4. ✅ Results page entrance animations

**Backend:**
1. ✅ Smart truncation fallback (if limit bypassed)
2. ✅ Remove few-shot examples from classify/explain
3. ✅ Schema compression

**Expected Impact:** 50% reduction in poor-quality inputs, 15% cost reduction

### Phase 3: Polish & Refinement (Week 5-6)

**Frontend:**
1. ✅ Visualization animations
2. ✅ Tab transition polish
3. ✅ Interactive element hover states

**Backend:**
1. ✅ Model performance monitoring
2. ✅ A/B test Qwen-7B vs Llama-3.1-8B for parse
3. ✅ Fallback chain optimization based on real metrics

**Expected Impact:** Best-in-class UX, optimized model selection

---

## 6. Success Metrics

### Cost & Performance Metrics

| Metric | Baseline | Target | Measurement |
|--------|----------|--------|-------------|
| Avg tokens/analysis | ~6000 | ~3500 | LLM service logs |
| Parse latency (p95) | 2500ms | 1500ms | API monitoring |
| Explain latency (p95) | 3000ms | 2500ms | API monitoring |
| User input length (avg) | 850 chars | 400 chars | Input tracking |
| Parse failure rate | 12% | < 5% | Error logs |

### User Experience Metrics

| Metric | Baseline | Target | Measurement |
|--------|----------|--------|-------------|
| Analyze button click rate | - | Track | Frontend analytics |
| Scenario template usage | 0% (n/a) | > 30% | Frontend analytics |
| User input abandonment | - | < 10% | Tracking (started input, left) |
| Results page load perceived speed | - | "Fast" rating > 80% | User feedback |
| Animation helpfulness | - | "Clear feedback" > 85% | User survey |

### Quality Metrics

| Metric | Baseline | Target | Measurement |
|--------|----------|--------|-------------|
| Classification confidence | 0.72 avg | > 0.80 | LLM service logs |
| Explanation quality (human rated) | - | > 4.0/5.0 | Manual review sample |
| Refine usage rate | 8% | Track | API logs (before/after) |

---

## 7. Risk Assessment & Mitigation

### Risk 1: Stricter Input Limits Frustrate Users

**Likelihood:** Medium
**Impact:** Medium

**Mitigation:**
- Provide clear, actionable error messages
- Offer "Condense My Scenario" helper (future: LLM-powered)
- Show examples of good vs. bad scenarios
- Make templates prominent

### Risk 2: Task-Specific Models Degrade Quality

**Likelihood:** Low
**Impact:** High

**Mitigation:**
- A/B test before full rollout (20% of users)
- Monitor parse failure rate daily
- Keep fallback to current chain if quality drops
- Manual review of 50 analyses per model change

### Risk 3: Animations Hurt Performance on Low-End Devices

**Likelihood:** Medium
**Impact:** Low

**Mitigation:**
- Respect `prefers-reduced-motion` (disable animations)
- Test on low-end Android devices (< $200 phones)
- Use `will-change` judiciously
- Lazy load animations (only when in viewport)

### Risk 4: Token Optimizations Break Edge Cases

**Likelihood:** Medium
**Impact:** Medium

**Mitigation:**
- Gradual rollout (optimize parse first, then others)
- Comprehensive regression testing (test suite with 100+ scenarios)
- Monitor error rates per optimization
- Easy rollback mechanism (feature flags)

---

## 8. Future Enhancements (Post-Implementation)

### LLM-Powered Input Optimization

**Concept:** "Condense My Scenario" button

User provides verbose input → LLM extracts key elements → structured output

**Implementation:**
```python
async def condense_scenario(verbose_input: str) -> str:
    """Use Qwen-7B to extract key game theory elements."""
    prompt = f"""Extract ONLY the essential game theory elements from this scenario:

{verbose_input}

Output a condensed version (< 300 chars) including:
- Players
- Actions
- Timing
- Stakes

Omit: background, emotions, hypotheticals."""
    return await llm_client.complete(prompt, max_tokens=400)
```

### Smart Template Recommendations

Analyze user's draft → suggest most relevant template

### Adaptive Token Budgets

Monitor per-user success rate → increase budget if high failure rate

### Multi-Language Support

Optimizations translate to other languages (context limits, guidance)

---

## 9. Appendix

### A. Model Testing Script

```bash
# Run model comparison
cd backend
python scripts/benchmark_models.py \
  --models "Qwen/Qwen2.5-7B-Instruct,Qwen/Qwen2.5-72B-Instruct,meta-llama/Llama-3.3-70B-Instruct" \
  --tasks "parse,explain" \
  --scenarios "test_scenarios.json" \
  --iterations 20
```

### B. Token Estimation Tool

```python
# Estimate tokens for a scenario
from backend.src.utils.token_counter import estimate_tokens

scenario = "Your scenario here..."
estimated = estimate_tokens(scenario)
print(f"Input: ~{estimated['input']} tokens")
print(f"Parse output: ~{estimated['parse_output']} tokens")
print(f"Total: ~{estimated['total']} tokens")
```

### C. Animation Testing Checklist

- [ ] Test on Chrome, Firefox, Safari
- [ ] Test on iOS (Safari) and Android (Chrome)
- [ ] Enable "Reduce Motion" in OS settings → animations disabled
- [ ] Throttle CPU in DevTools (4x slowdown) → still smooth
- [ ] Test on slow network (3G) → loading animation appears quickly

### D. User Guidance Copy (Exact Text)

**Placeholder Text:**
```
Describe your strategic situation. Include:
• Who are the players?
• What choices do they have?
• When do they decide (simultaneous or sequential)?
• What are the stakes?

Example: "Two companies competing on price..."
```

**Character Counter (States):**
```
< 50 chars: "Too short. Describe the scenario in more detail."
50-200 chars: "Good start! Add more details about actions and stakes."
200-800 chars: [No message, green border]
800-1000 chars: "This is detailed. Longer scenarios may take more time."
1000-1500 chars: ⚠️ "Consider focusing on key strategic elements."
1500-2000 chars: 🔴 "Please shorten your scenario. Focus on players, actions, and outcomes."
> 2000 chars: 🚫 "Scenario too long (2347/2000). Remove background details."
```

**Error Message (Over Limit):**
```
Your scenario is too long (2500 characters max: 2000).

Tips to condense:
✓ Focus on: players, their actions, timing, and stakes
✗ Remove: background story, emotions, hypotheticals

Need help? Try one of our templates below.
```

---

## 10. Conclusion

This proposal addresses Wraith's current Hugging Face usage challenges through:

1. **Optimized model selection**: Task-specific models (7B for parse, 72B for explain)
2. **Controlled context**: 2000 char input limit, differentiated token budgets
3. **Clear user guidance**: Templates, real-time feedback, smart suggestions
4. **Purposeful animations**: Loading states, button feedback, results entrance

**Expected Outcomes:**
- **40% cost reduction** through token optimization
- **30% latency improvement** through model selection
- **50% improvement in input quality** through guidance
- **Significantly better UX** through animations and feedback

**Implementation:** Phased rollout over 6 weeks with continuous monitoring

**Next Steps:**
1. Review and approve proposal
2. Backend team: Implement Phase 1 optimizations
3. Frontend team: Implement input guidance and animations
4. Joint: A/B test task-specific models (20% traffic)
5. Monitor metrics and iterate

---

**Document Owner:** Development Team
**Reviewers:** Product, Engineering, UX
**Last Updated:** 2026-02-07
**Status:** Awaiting Approval
