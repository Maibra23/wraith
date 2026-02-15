# Game Theory Reference Specification

**Version**: 1.0  
**Status**: Authoritative Reference  
**Purpose**: Single source of truth for game type enumeration, solver routing, classification rules, and visualization strategy. Suitable for implementation, maintenance, and future extensions.

---

## 1. Game Type Enumeration

### 1.1 Overview

The system supports 32 game types organized into 7 categories. Each game type has:
- **Enum value**: Programmatic identifier (snake_case)
- **Display name**: Human-readable label for UI
- **Description**: Clear one-sentence explanation
- **Primary solution concept**: First-priority solution concept for solving
- **Visualization strategy**: How to render the game to the user

### 1.2 Solution Concepts (Reference)

| Enum Value | Display Name | When Used |
|------------|--------------|-----------|
| `dominant_strategy` | Dominant Strategy | Games where one action is always best regardless of others |
| `nash_equilibrium` | Nash Equilibrium | Standard equilibrium; no unilateral deviation improves payoff |
| `subgame_perfect` | Subgame Perfect | Sequential games; equilibrium in every subgame |
| `bayesian_nash` | Bayesian Nash | Incomplete information; equilibrium given beliefs |
| `correlated` | Correlated Equilibrium | Coordination via external signals |
| `nash_bargaining_solution` | Nash Bargaining Solution | Cooperative surplus division |
| `mixed_strategy` | Mixed Strategy Nash | No pure NE; probabilistic strategies |
| `trembling_hand` | Trembling Hand Perfect | Robust to small mistakes |

### 1.3 Visualization Types

| Type | Description | Use Case |
|------|-------------|----------|
| `matrix` | 2D payoff matrix (rows x columns) | 2-player simultaneous games with 2–4 actions per player |
| `tree` | Decision tree / game tree | Sequential games; shows moves and payoffs at terminals |
| `bar` | Bar chart of payoffs or splits | Bargaining outcomes, surplus division, multi-player payoffs |
| `none` | No visualization | Complex games where matrix/tree not applicable |

### 1.4 Complete Game Type Table

#### Classic 2x2 Games

| Enum Value | Display Name | Description | Solution Concept | Visualization |
|------------|--------------|-------------|------------------|---------------|
| `prisoners_dilemma` | Prisoner's Dilemma | Both players have dominant strategy to defect, but mutual cooperation is Pareto superior | dominant_strategy, nash_equilibrium | matrix |
| `chicken` | Chicken (Hawk-Dove) | Two players choose to swerve or stay; worst outcome is mutual collision | nash_equilibrium, mixed_strategy | matrix |
| `stag_hunt` | Stag Hunt | Coordination game where cooperation yields highest payoff but requires mutual trust | nash_equilibrium, correlated | matrix |
| `battle_of_sexes` | Battle of the Sexes | Coordination game with asymmetric preferences; players prefer different equilibria | nash_equilibrium, mixed_strategy | matrix |
| `matching_pennies` | Matching Pennies | Zero-sum game where one player wants to match, the other to mismatch | mixed_strategy | matrix |
| `deadlock` | Deadlock | Both players have dominant strategy and equilibrium is Pareto optimal | dominant_strategy, nash_equilibrium | matrix |
| `harmony` | Harmony | Cooperation is dominant strategy for both players | dominant_strategy, nash_equilibrium | matrix |
| `coordination` | Pure Coordination | Players have identical preferences and want to coordinate on same action | nash_equilibrium, correlated | matrix |

#### Bargaining Games

| Enum Value | Display Name | Description | Solution Concept | Visualization |
|------------|--------------|-------------|------------------|---------------|
| `nash_bargaining` | Nash Bargaining | Two parties negotiate division of surplus with disagreement point | nash_bargaining_solution | bar |
| `ultimatum_game` | Ultimatum Game | Proposer makes take-it-or-leave-it offer; responder accepts or rejects | subgame_perfect, nash_equilibrium | tree |
| `alternating_offers` | Alternating Offers (Rubinstein) | Players take turns making offers with time discounting | subgame_perfect | tree |
| `divide_dollar` | Divide the Dollar | Players simultaneously demand share; if total exceeds 100%, both get nothing | nash_equilibrium | bar |
| `kalai_smorodinsky` | Kalai-Smorodinsky Bargaining | Bargaining solution based on monotonicity and equal gains relative to ideal | nash_bargaining_solution | bar |

#### Sequential Games

| Enum Value | Display Name | Description | Solution Concept | Visualization |
|------------|--------------|-------------|------------------|---------------|
| `stackelberg` | Stackelberg Competition | Leader moves first, follower observes and responds | subgame_perfect | tree |
| `centipede` | Centipede Game | Players alternate between taking or passing; pot grows but taking ends game | subgame_perfect | tree |
| `trust_game` | Trust Game (Investment Game) | Trustor sends money that gets multiplied; trustee decides how much to return | subgame_perfect | tree |
| `entry_deterrence` | Entry Deterrence | Incumbent decides whether to deter entry; entrant decides whether to enter | subgame_perfect | tree |

#### Repeated Games

| Enum Value | Display Name | Description | Solution Concept | Visualization |
|------------|--------------|-------------|------------------|---------------|
| `repeated_prisoners_dilemma` | Repeated Prisoner's Dilemma | Prisoner's dilemma played multiple times with memory of past actions | subgame_perfect, nash_equilibrium | matrix + bar |
| `grim_trigger` | Grim Trigger Strategy | Cooperate until defection, then defect forever | subgame_perfect | matrix |
| `tit_for_tat` | Tit-for-Tat Strategy | Start cooperating, then copy opponent's previous action | nash_equilibrium | matrix |
| `forgiving_tit_for_tat` | Forgiving Tit-for-Tat | Like tit-for-tat but occasionally forgives defection | nash_equilibrium | matrix |

#### Multi-player Games

| Enum Value | Display Name | Description | Solution Concept | Visualization |
|------------|--------------|-------------|------------------|---------------|
| `public_goods` | Public Goods Game | Players decide how much to contribute to shared pool that benefits everyone | nash_equilibrium | bar |
| `tragedy_of_commons` | Tragedy of the Commons | Shared resource depletes when individuals overuse for personal gain | nash_equilibrium | bar |
| `volunteer_dilemma` | Volunteer's Dilemma | Someone must volunteer to pay cost for everyone to benefit | nash_equilibrium, mixed_strategy | bar |
| `minority_game` | Minority Game | Players win by being in the minority; anti-coordination | mixed_strategy | bar |

#### Signaling Games

| Enum Value | Display Name | Description | Solution Concept | Visualization |
|------------|--------------|-------------|------------------|---------------|
| `beer_quiche` | Beer-Quiche Game | Sender signals type through action; receiver updates beliefs and responds | bayesian_nash, subgame_perfect | tree |
| `job_market_signaling` | Job Market Signaling | Workers signal ability through education; employers infer productivity | bayesian_nash | tree |
| `cheap_talk` | Cheap Talk | Costless communication before action; credibility depends on aligned interests | bayesian_nash | tree |

#### Auction Games

| Enum Value | Display Name | Description | Solution Concept | Visualization |
|------------|--------------|-------------|------------------|---------------|
| `first_price_auction` | First-Price Sealed-Bid Auction | Highest bidder wins and pays their bid | bayesian_nash | bar |
| `second_price_auction` | Second-Price (Vickrey) Auction | Highest bidder wins but pays second-highest bid | dominant_strategy, bayesian_nash | bar |
| `all_pay_auction` | All-Pay Auction | All bidders pay their bids regardless of winning | bayesian_nash, mixed_strategy | bar |
| `common_value_auction` | Common Value Auction | Object has same value to all bidders but value is uncertain | bayesian_nash | bar |

---

## 2. Solver Routing Behavior

### 2.1 Solver Types

| Solver Name | Solution Concept | Deterministic | Description |
|-------------|------------------|---------------|-------------|
| `dominant_strategy_solver` | dominant_strategy | Yes | Iterate over actions; identify dominant action per player |
| `nash_solver` | nash_equilibrium | Yes | Best-response analysis; find fixed points |
| `backward_induction_solver` | subgame_perfect | Yes | Solve from terminal nodes upward |
| `bayesian_solver` | bayesian_nash | Partial | Belief updating + best response; may need numerical search |
| `correlated_solver` | correlated | Yes | Linear program for correlated equilibrium |
| `bargaining_solver` | nash_bargaining_solution | Yes | Nash product maximization given reservation values |
| `mixed_strategy_solver` | mixed_strategy | Yes | Solve indifference conditions |
| `trembling_hand_solver` | trembling_hand | Yes | Perturbed best responses |
| `llm_fallback_solver` | (varies) | No | LLM-based solution when deterministic solver fails |

### 2.2 Deterministic vs LLM-Based

**Deterministic solvers** are used when:
- Game structure is fully specified (players, actions, payoffs)
- Solution concept has a well-defined algorithm
- All required inputs (e.g., reservation values for bargaining) are available

**LLM fallback solver** is used when:
- Deterministic solver raises an error or times out
- Game structure is incomplete or ambiguous (e.g., missing payoffs)
- Scenario does not fit a standard game form (non-standard actions, >5 players)
- Verification of deterministic solution fails

### 2.3 When and Why an LLM is Required

| Stage | LLM Required? | Reason |
|-------|---------------|--------|
| **Context parsing** | Yes | Natural language → structured GameContext. No deterministic parser for free-form text. |
| **Game classification** | Optional | Deterministic rules (keywords + structural features) run first. LLM used if confidence < threshold or as secondary validator. |
| **Game solving** | Fallback only | Deterministic solvers preferred. LLM used when solver fails or verification rejects. |
| **Explanation generation** | Yes | Produce plain-language explanation from technical solution. Requires NLG. |

### 2.4 Routing Logic

```
INPUT: game_type (GameType), context (GameContext)
OUTPUT: solver_name, fallback_solver, requires_sequential, requires_bayesian

1. Look up GAME_CHARACTERISTICS[game_type]
2. primary_concept = solution_concepts[0]
3. solver_name = SOLVER_MAP[primary_concept]
4. fallback_solver = "llm_fallback_solver"
5. requires_sequential = (timing == "sequential")
6. requires_bayesian = (information in ["incomplete", "asymmetric"])
7. RETURN {solver_name, solution_concepts, fallback_solver, requires_sequential, requires_bayesian}
```

### 2.5 Solution Concept to Solver Mapping

| Solution Concept | Solver Name |
|------------------|-------------|
| dominant_strategy | dominant_strategy_solver |
| nash_equilibrium | nash_solver |
| subgame_perfect | backward_induction_solver |
| bayesian_nash | bayesian_solver |
| correlated | correlated_solver |
| nash_bargaining_solution | bargaining_solver |
| mixed_strategy | mixed_strategy_solver |
| trembling_hand | trembling_hand_solver |

---

## 3. Game Classification Rules

### 3.1 Inputs Required

Classification accepts a **GameContext** (or dict equivalent) with:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `raw_scenario` | string | Yes | Original natural language scenario text |
| `timing` | string | Yes | "simultaneous", "sequential", or "repeated" |
| `information` | string | Yes | "complete", "incomplete", or "asymmetric" |
| `players` | list | Yes | List of player objects; length determines num_players |
| `actions` | dict | Yes | player_id → list of action strings |
| `outside_options` | dict | No | player_id → BATNA value; key for bargaining |
| `payoffs` | list | No | Payoff objects; used for verification |

### 3.2 Check Functions (Structural Predicates)

| Function | Returns | Description |
|----------|---------|-------------|
| `check_has_outside_options(context)` | bool | context.outside_options is non-empty dict |
| `check_is_sequential(context)` | bool | context.timing == "sequential" |
| `check_is_simultaneous(context)` | bool | context.timing == "simultaneous" |
| `check_is_repeated(context)` | bool | context.timing == "repeated" |
| `check_has_incomplete_info(context)` | bool | context.information in ["incomplete", "asymmetric"] |
| `check_is_two_player(context)` | bool | len(context.players) == 2 |
| `check_is_multiplayer(context)` | bool | len(context.players) > 2 |
| `check_has_binary_actions(context)` | bool | All players have exactly 2 actions |

### 3.3 Classification Rule Priority Order

Rules are evaluated in **descending priority**. First match wins.

| Priority | Rule Name | Game Types | Preconditions | Decision Logic |
|----------|-----------|------------|---------------|----------------|
| 100 | ultimatum_pattern | ultimatum_game | timing=sequential, 2 players | raw_scenario contains "take it or leave it" OR "final offer" OR "accept or reject" OR "one chance" OR "ultimatum" |
| 95 | bargaining_with_batna | nash_bargaining | 2 players, has_outside_options | 2+ keywords from {negotiate, bargain, split, offer, deal, salary, batna} OR has_outside_options |
| 90 | auction_pattern | first_price_auction, second_price_auction, all_pay_auction, common_value_auction | (none) | raw_scenario contains "auction" OR "bid". Sub-rules: "second price"/"vickrey"→second_price; "all pay"→all_pay; "common value"/"winner's curse"→common_value; else→first_price |
| 85 | signaling_pattern | beer_quiche, job_market_signaling, cheap_talk | info=incomplete/asymmetric, timing=sequential | Job keywords (education, degree, credential, hire, wage, productivity)→job_market_signaling. "cheap talk"→cheap_talk. Else 2+ signal keywords→beer_quiche |
| 80 | repeated_game_pattern | repeated_prisoners_dilemma, grim_trigger, tit_for_tat, forgiving_tit_for_tat | timing=repeated | "grim"/"trigger"/"punish forever"→grim_trigger. "tit for tat" + "forgiv"→forgiving_tit_for_tat. "tit for tat"→tit_for_tat. Else→repeated_prisoners_dilemma |
| 75 | public_goods_pattern | public_goods, tragedy_of_commons, volunteer_dilemma | (none) | Commons keywords (commons, shared resource, overuse, deplete, fishing, grazing)→tragedy_of_commons. 2+ public keywords (contribute, public, shared pool, free ride, collective)→public_goods. "volunteer"/"step up"/"bystander"→volunteer_dilemma |
| 70 | sequential_leader_follower | stackelberg, entry_deterrence, trust_game | timing=sequential, 2 players | Entry keywords (entry, entrant, incumbent, market, deter)→entry_deterrence. Stack keywords (leader, follower, first mover, commit)→stackelberg. 2+ trust keywords (trust, invest, return, send, multiply)→trust_game |
| 65 | prisoners_dilemma_pattern | prisoners_dilemma | timing=simultaneous, 2 players | 2+ keywords from {cooperate, defect, betray, confess, silent, free rider} OR (("both"/"better"/"worse") AND ("tempt"/"cheat"/"defect")) |
| 60 | coordination_pattern | stag_hunt, battle_of_sexes, coordination | timing=simultaneous, 2 players | Stag keywords (stag, hare, hunt, risky, safe choice)→stag_hunt. BOS patterns (prefer different, my preference, compromise)→battle_of_sexes. 2+ coord keywords (coordinate, same, align, synchronize, match, standard)→coordination |

### 3.4 Keyword Fallback

If no rule matches:
1. Extract keywords from `raw_scenario` using `extract_keywords_from_scenario`
2. For each GameType, compute `keyword_score = matched_keywords / total_keywords`
3. Compute `structural_score` from timing, information, player count, outside_options, is_2x2
4. Select GameType with highest combined score
5. If best score < 0.1, default to `prisoners_dilemma` with confidence 0.30

### 3.5 Confidence Adjustment

Final confidence = rule_confidence × 0.6 + keyword_score × 0.2 + structural_score × 0.2  
Clamped to [0.0, 1.0].

---

## 4. Visualization Strategy by Game Type

### 4.1 Matrix Games (2x2 or small simultaneous)

**Applicable**: prisoners_dilemma, chicken, stag_hunt, battle_of_sexes, matching_pennies, deadlock, harmony, coordination, grim_trigger, tit_for_tat, forgiving_tit_for_tat

**Data**: `{rows: player_1_actions, cols: player_2_actions, cells: [[payoff_p1, payoff_p2], ...]}`

**Rendering**: Rows = one player's actions, columns = other's. Each cell shows (p1, p2) payoffs. Highlight equilibrium cell(s).

### 4.2 Tree Games (Sequential)

**Applicable**: ultimatum_game, alternating_offers, stackelberg, centipede, trust_game, entry_deterrence, beer_quiche, job_market_signaling, cheap_talk

**Data**: `{root: node_id, nodes: {id: {player, actions: [{action, child}], payoffs?, is_terminal}}}`

**Rendering**: Nodes from root to leaves. Non-terminal: show player and branches. Terminal: show payoff vector. Highlight equilibrium path.

### 4.3 Bar Games (Bargaining, Multi-player, Auctions)

**Applicable**: nash_bargaining, divide_dollar, kalai_smorodinsky, public_goods, tragedy_of_commons, volunteer_dilemma, minority_game, all auction types

**Data**: `{labels: [player_ids], values: [payoffs or shares], title: string}`

**Rendering**: Horizontal or vertical bars. For bargaining: show split, reservation values, surplus.

### 4.4 None

**Applicable**: Complex or non-standard games where matrix/tree/bar would mislead. Use textual explanation only.

---

## 5. Extension Guidelines

### 5.1 Adding a New Game Type

1. Add enum value to `GameType` in `definitions.py`
2. Add `GameCharacteristics` entry to `GAME_CHARACTERISTICS`
3. Add row to Section 1.4 of this spec
4. Add keywords for classification
5. Create classification rule if pattern is distinctive, or rely on keyword fallback
6. Implement or extend solver if new solution concept needed
7. Define visualization strategy

### 5.2 Adding a New Classification Rule

1. Implement `rule_*(context) -> Optional[Tuple[GameType, float, str]]`
2. Add `ClassificationRule` to `GameClassifier.RULES` with appropriate priority
3. Document in Section 3.3 of this spec

### 5.3 Adding a New Solver

1. Implement solver module
2. Add to `SOLVER_MAP` in `SolverRouter` if new solution concept
3. Document in Section 2.1 and 2.5 of this spec

---

## 6. References

- Implementation: `backend/src/game_theory/definitions.py`, `backend/src/game_theory/rules.py`
- LLM prompts: `specs/01-backend/llm/llm_prompts.md`
- API contracts: `specs/00-foundation/api_contracts.md`
