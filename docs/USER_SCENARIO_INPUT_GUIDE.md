# User Scenario Input Guide

A comprehensive guide for users to effectively input game theory scenarios into Wraith for strategic analysis.

---

## Table of Contents

1. [What is a "Scenario"?](#1-what-is-a-scenario)
2. [Required Parameters](#2-required-parameters)
3. [Input Format Guidelines](#3-input-format-guidelines)
4. [Technical Constraints](#4-technical-constraints)
5. [Step-by-Step Input Process](#5-step-by-step-input-process)
6. [Input Templates by Game Type](#6-input-templates-by-game-type)
7. [Common Mistakes and How to Avoid Them](#7-common-mistakes-and-how-to-avoid-them)
8. [Interface Enhancement Recommendations](#8-interface-enhancement-recommendations)

---

## 1. What is a "Scenario"?

A **scenario** is a natural language description of a strategic situation where two or more decision-makers (players) must choose actions that affect each other's outcomes.

### Key Characteristics

| Element | Description | Example |
|---------|-------------|---------|
| **Players** | Who is making decisions | "You and your roommate", "Two competing firms" |
| **Actions** | What each player can do | "Cooperate or defect", "Set price high or low" |
| **Payoffs** | What each player gains/loses | "If both cooperate, each gets $50" |
| **Timing** | When decisions happen | "At the same time", "One after the other" |

### What Wraith Does With Your Scenario

```
Your Scenario → Parse → Classify → Solve → Verify → Explain
     ↓              ↓         ↓        ↓         ↓         ↓
Natural text   Extract   Identify   Find      Check    Generate
              structure  game type  equilibrium math   insights
```

---

## 2. Required Parameters

### Essential Elements (MUST Include)

Every scenario should clearly specify these four elements:

#### 2.1 Players
**What**: Who are the decision-makers?

| Good | Poor |
|------|------|
| "Alice and Bob are negotiating..." | "Someone is negotiating..." |
| "Two firms, Alpha Corp and Beta Inc..." | "Companies are competing..." |
| "You and your employer..." | "A negotiation is happening..." |

**Tip**: Use distinct names or labels (You/Opponent, Firm A/Firm B, Player 1/Player 2).

#### 2.2 Actions
**What**: What can each player do?

| Good | Poor |
|------|------|
| "Each can choose High price or Low price" | "They make pricing decisions" |
| "You can Accept, Negotiate, or Reject" | "You decide what to do" |
| "The entrant can Enter or Stay Out" | "There's an entry decision" |

**Tip**: List all available actions explicitly for each player.

#### 2.3 Payoffs
**What**: What happens for each combination of actions?

| Good | Poor |
|------|------|
| "If both price high: $100 each. If both price low: $60 each. If one high, one low: high gets $40, low gets $120." | "Higher prices mean more profit" |
| "Cooperation yields 5 points each; defection against cooperator yields 8 vs 0" | "Defecting is tempting" |

**Tip**: State the outcome for EVERY combination of actions.

#### 2.4 Timing
**What**: When do players make their decisions?

| Keyword | Meaning | Example |
|---------|---------|---------|
| "simultaneously", "at the same time" | Players decide without knowing others' choices | Pricing decisions |
| "sequentially", "one after another", "observes and then" | Later players see earlier moves | Negotiation rounds |
| "repeatedly", "every day/week", "ongoing" | The game happens multiple times | Long-term competition |

---

### Optional Elements (Include When Applicable)

#### 2.5 BATNA (Best Alternative to Negotiated Agreement)
**When**: Bargaining and negotiation scenarios.

| Good | Poor |
|------|------|
| "Your current job pays $50,000" (BATNA = $50K) | "You have options" |
| "The seller can sell elsewhere for $80" | "The seller has alternatives" |

#### 2.6 Information Structure
**When**: Signaling games or situations with hidden information.

| Good | Poor |
|------|------|
| "The employer cannot directly observe the candidate's ability" | "There's uncertainty" |
| "Bidders don't know each other's valuations" | "It's an auction" |

#### 2.7 Coalition Values
**When**: Cooperative games with multiple players forming groups.

| Good | Poor |
|------|------|
| "A alone: $50K, B alone: $30K, A+B together: $100K" | "They can work together" |
| "All three together generate $400K in savings" | "Cooperation is beneficial" |

---

## 3. Input Format Guidelines

### Natural Language Best Practices

#### DO:
- Use clear, consistent player labels throughout
- State all payoffs numerically when possible
- Explicitly describe the timing of decisions
- Include what happens if no agreement is reached (for bargaining)

#### DON'T:
- Use pronouns without clear referents ("they", "it")
- Leave payoffs ambiguous ("one wins, one loses")
- Assume the system knows domain-specific context
- Mix multiple unrelated decisions in one scenario

### Recommended Structure

```
[WHO] are involved in [SITUATION].

[TIMING]: They decide [simultaneously/sequentially/repeatedly].

[PLAYER 1] can [ACTION 1] or [ACTION 2].
[PLAYER 2] can [ACTION A] or [ACTION B].

PAYOFFS:
- If [Action 1, Action A]: [Player 1 gets X, Player 2 gets Y]
- If [Action 1, Action B]: [Player 1 gets X, Player 2 gets Y]
- If [Action 2, Action A]: [Player 1 gets X, Player 2 gets Y]
- If [Action 2, Action B]: [Player 1 gets X, Player 2 gets Y]

[OPTIONAL: BATNAs, information structure, etc.]
```

---

## 4. Technical Constraints

### Context Length Limits

| Range | Status | Recommendation |
|-------|--------|----------------|
| 50-500 chars | Minimal | Add more detail for better analysis |
| **500-2000 chars** | **Optimal** | Best balance of detail and processing |
| 2000-4000 chars | Acceptable | May have longer processing time |
| 4000+ chars | Risky | May truncate; simplify if possible |

**Why it matters**: The AI model has a context window. Very long inputs may:
- Cause truncated or incomplete analysis
- Increase processing time significantly
- Lead to errors in complex multi-step reasoning

### Complexity Guidelines

| Factor | Recommended | Maximum | Notes |
|--------|-------------|---------|-------|
| **Players** | 2-3 | 5 | More players = exponentially more complexity |
| **Actions per player** | 2-3 | 5 | Keep action sets manageable |
| **Payoff outcomes** | 4-9 | 25 | Complete payoff specification preferred |
| **Nesting** | None | 1 level | Avoid "if X, then if Y, then if Z..." |

### What the System Handles Well

| Scenario Type | Support Level | Notes |
|---------------|---------------|-------|
| Classic 2x2 games | Excellent | Prisoner's Dilemma, Chicken, etc. |
| Bargaining/Negotiation | Excellent | Nash bargaining, ultimatum games |
| Sequential games | Good | Stackelberg, entry deterrence |
| Auctions | Good | First-price, second-price, all-pay |
| Cooperative/Coalition | Good | Shapley values, cost sharing |
| Repeated games | Moderate | Tit-for-tat, grim trigger |
| Signaling games | Moderate | Job market signaling, cheap talk |

---

## 5. Step-by-Step Input Process

### Step 1: Identify the Players
Ask yourself:
- Who are the decision-makers? (Not observers or the market)
- How many distinct decision-makers are there?
- What should I call them?

**Write**: "Two firms, TechCorp and DataInc, are competing in the cloud market."

### Step 2: Define the Actions
Ask yourself:
- What choices does each player have?
- Are the choices discrete (High/Low) or continuous (any price)?
- Are they the same for all players?

**Write**: "Each firm can set their service price High ($100/month) or Low ($60/month)."

### Step 3: Specify the Timing
Ask yourself:
- Do players decide at the same time?
- Does one player move first and the other observe?
- Does this happen once or repeatedly?

**Write**: "They set prices simultaneously each quarter."

### Step 4: Enumerate Payoffs
Ask yourself:
- What happens for each combination?
- Can I express outcomes numerically?
- Are there ties or close outcomes?

**Write**:
```
If both price High: each earns $500K profit.
If both price Low: each earns $300K profit.
If TechCorp prices High and DataInc prices Low: TechCorp gets $200K, DataInc gets $600K.
If TechCorp prices Low and DataInc prices High: TechCorp gets $600K, DataInc gets $200K.
```

### Step 5: Add Context (Optional)
Ask yourself:
- Is there a fallback option (BATNA)?
- Is information complete or asymmetric?
- Are there constraints or special rules?

**Write**: "If either firm exits the market entirely, they can pivot to consulting for $250K guaranteed."

### Step 6: Review and Submit
Checklist:
- [ ] Players are clearly identified
- [ ] All actions are listed
- [ ] Timing is explicit
- [ ] All payoff combinations are covered
- [ ] Length is under 2000 characters (ideally)

---

## 6. Input Templates by Game Type

### Template A: Classic 2x2 Game

```
[Player 1] and [Player 2] are [situation description].

Each can choose to [Action A] or [Action B].

Payoffs:
- Both [Action A]: [P1 gets X], [P2 gets Y]
- Both [Action B]: [P1 gets X], [P2 gets Y]
- [P1 Action A, P2 Action B]: [P1 gets X], [P2 gets Y]
- [P1 Action B, P2 Action A]: [P1 gets X], [P2 gets Y]

They decide simultaneously.
```

**Example (Prisoner's Dilemma)**:
```
Two suspects, Alex and Jordan, are interrogated separately.

Each can Confess or Stay Silent.

Payoffs (years in prison, lower is better):
- Both Stay Silent: Alex gets 1 year, Jordan gets 1 year
- Both Confess: Alex gets 5 years, Jordan gets 5 years
- Alex Confesses, Jordan Silent: Alex goes free, Jordan gets 10 years
- Alex Silent, Jordan Confesses: Alex gets 10 years, Jordan goes free

They decide simultaneously without communication.
```

### Template B: Bargaining/Negotiation

```
[Player 1] and [Player 2] are negotiating over [resource/deal].

The total value available is [amount].

[Player 1]'s outside option (BATNA): [value if no deal]
[Player 2]'s outside option (BATNA): [value if no deal]

[Player 1] proposes a split. [Player 2] can Accept or Reject.
If rejected, both get their BATNA.
```

**Example**:
```
Emma (employee) and Acme Corp (employer) are negotiating salary.

The position is worth up to $120,000 to Acme.

Emma's outside option: Her current job pays $75,000.
Acme's outside option: Hiring the next candidate costs $15,000 in delays.

Emma proposes a salary. Acme can Accept or Reject.
If rejected, Emma stays at her current job and Acme incurs hiring delays.
```

### Template C: Sequential Game

```
[Leader] moves first, choosing [Action 1] or [Action 2].
[Follower] observes the leader's choice, then chooses [Action A] or [Action B].

Payoffs:
- Leader [Action 1], Follower [Action A]: Leader gets X, Follower gets Y
- Leader [Action 1], Follower [Action B]: Leader gets X, Follower gets Y
- Leader [Action 2], Follower [Action A]: Leader gets X, Follower gets Y
- Leader [Action 2], Follower [Action B]: Leader gets X, Follower gets Y
```

**Example (Entry Deterrence)**:
```
A startup (Entrant) decides whether to Enter or Stay Out of a market.
The incumbent (BigCorp) observes the startup's decision.

If the startup Enters, BigCorp can Fight (price war) or Accommodate.

Payoffs:
- Stay Out: Startup gets $0, BigCorp gets $10M
- Enter + Fight: Startup loses $2M, BigCorp gets $2M
- Enter + Accommodate: Startup gets $4M, BigCorp gets $4M
```

### Template D: Auction

```
[N] bidders compete in a [first-price/second-price/all-pay] sealed-bid auction.

Bidder valuations:
- [Bidder 1] values the item at $[amount]
- [Bidder 2] values the item at $[amount]
...

Rules: [Highest bidder wins. Winner pays their bid / second-highest bid / all pay].
```

**Example**:
```
Two companies bid in a first-price sealed-bid auction for a contract.

Bidder valuations:
- AlphaTech values the contract at $500,000
- BetaSoft values the contract at $400,000

Rules: Highest bidder wins and pays their bid amount.
Each bidder knows their own valuation but not the competitor's.
```

### Template E: Cooperative/Coalition Game

```
[N] players can form coalitions to share [resource/cost/benefit].

Individual values:
- [Player 1] alone: [value]
- [Player 2] alone: [value]
- [Player 3] alone: [value]

Coalition values:
- [P1 + P2] together: [value]
- [P1 + P3] together: [value]
- [P2 + P3] together: [value]
- All three together: [value]

How should they split the gains/costs fairly?
```

**Example**:
```
Three towns can build a shared water treatment facility.

Individual costs if built alone:
- Town A alone: $50M
- Town B alone: $40M
- Town C alone: $30M

Joint construction costs:
- A + B together: $60M
- A + C together: $55M
- B + C together: $45M
- All three together: $80M

How should the $80M cost be fairly allocated?
```

---

## 7. Common Mistakes and How to Avoid Them

### Mistake 1: Missing Payoffs

**Problem**:
```
Two firms compete on price. If they both set high prices,
they make good profits. If one undercuts, they steal customers.
```

**Fix**:
```
Two firms compete on price.
- Both High: each earns $100K
- Both Low: each earns $40K
- One High, one Low: High earns $20K, Low earns $120K
```

### Mistake 2: Unclear Timing

**Problem**:
```
The employer makes an offer and the candidate decides.
```

**Fix**:
```
The employer makes an offer first. The candidate then observes
the offer and decides to Accept, Negotiate, or Reject.
```

### Mistake 3: Ambiguous Player References

**Problem**:
```
They each decide whether to cooperate. If they both do,
they get a good outcome. If one doesn't, they benefit.
```

**Fix**:
```
Alice and Bob each decide whether to Cooperate or Defect.
If both Cooperate: Alice gets 3, Bob gets 3.
If Alice Defects while Bob Cooperates: Alice gets 5, Bob gets 0.
If Bob Defects while Alice Cooperates: Alice gets 0, Bob gets 5.
If both Defect: Alice gets 1, Bob gets 1.
```

### Mistake 4: Overly Complex Scenarios

**Problem**:
```
Three companies are bidding on a project while also negotiating
partnership terms, and each has different information about
market conditions which affects their valuations, plus there's
a regulator who might intervene if prices go too high...
```

**Fix**: Break into separate scenarios or simplify:
```
Three companies bid on a project in a first-price sealed auction.
Company A values it at $1M, Company B at $800K, Company C at $600K.
Highest bidder wins and pays their bid.
```

### Mistake 5: No BATNA in Bargaining

**Problem**:
```
A buyer and seller negotiate over a used car.
```

**Fix**:
```
A buyer and seller negotiate over a used car.
The seller can sell to a dealer for $8,000 (seller's BATNA).
The buyer can buy a similar car elsewhere for $12,000 (buyer's BATNA).
The car is worth $10,000 to the buyer.
```

---

## 8. Interface Enhancement Recommendations

The following features would improve user experience based on technical constraints and common errors:

### 8.1 Input Validation Tooltips (Proposed)

Display contextual tooltips when users hover over or focus on the input area:

| Trigger | Tooltip Content |
|---------|-----------------|
| Empty input | "Start with: Who are the players? What can they do?" |
| < 100 chars | "Add more detail: payoffs, timing, alternatives" |
| > 3000 chars | "Consider simplifying. Very long scenarios may process slowly." |
| No numbers detected | "Tip: Numeric payoffs (e.g., $50, 5 points) improve analysis accuracy" |

### 8.2 Guided Input Wizard (Proposed)

A step-by-step modal for users unfamiliar with game theory:

```
Step 1/5: Players
┌─────────────────────────────────────────────┐
│ How many decision-makers?  [2] [3] [4+]     │
│                                             │
│ Player 1 name: [________________]           │
│ Player 2 name: [________________]           │
│                                             │
│                          [Next →]           │
└─────────────────────────────────────────────┘
```

Subsequent steps: Actions → Timing → Payoffs → Review

### 8.3 Smart Validation Before Submit (Proposed)

Pre-submit checklist that warns but doesn't block:

```
┌─────────────────────────────────────────────┐
│ ⚠ Pre-analysis Check                        │
│                                             │
│ ✓ Players identified                        │
│ ✓ Actions mentioned                         │
│ ⚠ Payoffs: Could not detect numeric values  │
│ ✓ Timing: Appears simultaneous              │
│                                             │
│ [Continue anyway] [Edit scenario]           │
└─────────────────────────────────────────────┘
```

### 8.4 Template Selector (Proposed)

Radio-button selection before the textarea:

```
What type of situation is this?

○ Competition (two sides choosing strategies)
○ Negotiation (splitting value or reaching agreement)
○ Sequential decision (one moves, then the other)
○ Auction (bidding for something)
○ Coalition (groups forming to share costs/benefits)
○ Not sure / Other

[Selected template pre-fills a scaffold in the textarea]
```

### 8.5 Character/Complexity Meter (Proposed)

Visual indicator next to the textarea:

```
Scenario Complexity: ████████░░ Good

Length: 847 chars (optimal: 500-2000)
Players detected: 2 ✓
Actions detected: 4 ✓
Numeric payoffs: Yes ✓
```

### 8.6 Inline Glossary (Proposed)

Hoverable terms that show definitions:

> "Your [BATNA] is your current job paying $50,000."
>                ↑
>   ┌──────────────────────────────────────┐
>   │ BATNA: Best Alternative to Negotiated│
>   │ Agreement. What you get if no deal   │
>   │ is reached.                          │
>   └──────────────────────────────────────┘

---

## Quick Reference Card

### The 4 Essentials

1. **PLAYERS**: Who decides? (2-5 distinct parties)
2. **ACTIONS**: What can each do? (2-4 options each)
3. **PAYOFFS**: What happens? (All combinations, with numbers)
4. **TIMING**: When? (Simultaneous / Sequential / Repeated)

### Optimal Input

- **Length**: 500-2000 characters
- **Format**: Natural language, clear structure
- **Numbers**: Include numeric payoffs when possible
- **Complete**: Cover all action combinations

### Common Game Types

| Pattern | You Should Include |
|---------|-------------------|
| "negotiate", "split", "deal" | BATNAs (outside options) |
| "first", "then", "observes" | Move order |
| "auction", "bid" | Valuations for each bidder |
| "coalition", "together", "share" | Values for each group combination |
| "repeated", "every day" | Mention frequency and duration |

---

*This guide is part of the Wraith Game Theory Analyzer documentation.*







● 🎉 100% Success - All Tests Passing

  The PUBLIC_GOODS fix is confirmed working. Here's the final status:

  Test Results Summary
  ┌────────────────┬───────────────────┐
  │     Metric     │       Value       │
  ├────────────────┼───────────────────┤
  │ Total Passed   │ 25/25 (100%)      │
  ├────────────────┼───────────────────┤
  │ Failed         │ 0                 │
  ├────────────────┼───────────────────┤
  │ Verified       │ 25/25             │
  ├────────────────┼───────────────────┤
  │ Avg Confidence │ 0.93              │
  ├────────────────┼───────────────────┤
  │ Total Time     │ 984.97s (~16 min) │
  └────────────────┴───────────────────┘
  Breakdown by Category
  ┌───────────────┬────────┬───────────────────┐
  │   Category    │ Result │    Solver Type    │
  ├───────────────┼────────┼───────────────────┤
  │ Matrix Games  │ 5/5 ✓  │ Deterministic     │
  ├───────────────┼────────┼───────────────────┤
  │ Bargaining    │ 3/3 ✓  │ Mixed (det + LLM) │
  ├───────────────┼────────┼───────────────────┤
  │ Sequential    │ 4/4 ✓  │ Deterministic     │
  ├───────────────┼────────┼───────────────────┤
  │ Cooperative   │ 3/3 ✓  │ LLM fallback      │
  ├───────────────┼────────┼───────────────────┤
  │ Auctions      │ 2/2 ✓  │ Deterministic     │
  ├───────────────┼────────┼───────────────────┤
  │ Full Pipeline │ 8/8 ✓  │ Pipeline          │
  └───────────────┴────────┴───────────────────┘
  The Fix Confirmed

  parse_ex_8:
    classification: "public_goods"  ← Correctly identified
    success: true                   ← Now passes (was failing)
    verified: true
    time_ms: 248979 (~4 min)

  ---
  System Status: Production Ready

  No changes needed. The system is working as intended:
  ┌────────────────┬───────────────────────────────────────────────────┐
  │   Component    │                      Status                       │
  ├────────────────┼───────────────────────────────────────────────────┤
  │ Parsing        │ ✅ Context expanded to 16384, retry logic working │
  ├────────────────┼───────────────────────────────────────────────────┤
  │ Classification │ ✅ All 35 game types supported                    │
  ├────────────────┼───────────────────────────────────────────────────┤
  │ Solving        │ ✅ Hybrid (deterministic + LLM fallback) working  │
  ├────────────────┼───────────────────────────────────────────────────┤
  │ Verification   │ ✅ 100% verification rate                         │
  ├────────────────┼───────────────────────────────────────────────────┤
  │ PUBLIC_GOODS   │ ✅ Fixed and passing                              │
  └────────────────┴───────────────────────────────────────────────────┘
  ---
  Performance Notes
  ┌───────────────────────┬──────────┬──────────────────────────────────────────────────┐
  │       Test Type       │ Avg Time │                      Notes                       │
  ├───────────────────────┼──────────┼──────────────────────────────────────────────────┤
  │ Deterministic solvers │ <1ms     │ Instant                                          │
  ├───────────────────────┼──────────┼──────────────────────────────────────────────────┤
  │ LLM fallback          │ 5-35s    │ Cooperative games take longer                    │
  ├───────────────────────┼──────────┼──────────────────────────────────────────────────┤
  │ Full pipeline         │ 90-250s  │ Parsing + classification + solving + explanation │
  └───────────────────────┴──────────┴──────────────────────────────────────────────────┘
  The full pipeline tests take 1.5-4 minutes each because they run the complete flow (parse → classify → solve → verify → explain) with the local LLM.

  ---
  What's Done

  1. ✅ JSON parsing fixed (context length issue)
  2. ✅ PUBLIC_GOODS support added
  3. ✅ 25/25 tests passing
  4. ✅ User Scenario Input Guide created (docs/USER_SCENARIO_INPUT_GUIDE.md)

  The LLM integration is complete and verified. The system is ready for use.