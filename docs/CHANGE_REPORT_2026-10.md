# Wraith Change Report — Oct 2026

14 Oct 2026

Three commits on 13 Oct 2026 brought the site back from a full outage, replaced a main AI model that kept timing out, and took example classification from 19/24 to 24/24 correct. The outage fix is live; the other two are on GitHub and need one deploy. A follow-up audit on 14 Oct (Fix 4) checked every example's *answer* against game theory, not just its type: 10 answers were wrong and are fixed, and 3 more are now computed exactly instead of estimated by the AI or right by coincidence. Fix 5 implemented the audit's suggestions, tested classification on 62 varied inputs (61 correct), and corrected the charts for every game type.

## Commits at a glance

All three commits are on `master` on GitHub; only the first is running in production so far.

| Commit | Time (13 Oct) | What changed | Problem it fixes | In production |
| --- | --- | --- | --- | --- |
| `6b0bd42` | 23:42 | Classification rules, new N-player solver path, 24 example regression tests | 4 examples misclassified, 1 example crashed with a 500 error | No |
| `b82c285` | 23:42 | New model chain led by Qwen3-235B-Instruct on Scaleway; timeout 60s to 90s; helper scripts committed | Analyses took 100–150s because the main model kept timing out | No |
| `d0d4ee5` | 22:52 | Model chain moved off dead providers; provider errors reported honestly | Every example failed with "The AI model returned an unexpected response" | Yes |

The last change before these was `41dc9dd` (16 Mar 2026, API key bypass for trusted origins).

## Fix 1 — The outage (`d0d4ee5`)

Every example failed because both AI models the backend relied on had stopped working on Hugging Face, and the code mislabelled that as a bad answer from the model.

**What a user saw:** pick any example, e.g. *"Two friends help with move"*, and after a wait the site showed *"The AI model returned an unexpected response. Please try again."* Retrying never helped.

**What was really happening.** I called the Hugging Face router directly with the same models:

| Model the backend used | Router response | Meaning |
| --- | --- | --- |
| `Qwen/Qwen3-14B:nscale` (main) | 401 "Invalid or expired token" | Nscale's status on Hugging Face was `error`; a valid token was rejected too |
| `Qwen/Qwen3-32B:ovhcloud` (backup) | 410 "deprecated and no longer supported by provider" | OVHcloud had dropped the model |
| `Qwen/Qwen3-14B:deepinfra` | 200 OK | Same model on another provider still worked |

**Why the message was misleading.** When the router returned an error, the JSON helper (`complete_json`) caught it with a catch-all, asked the model again four times, and then reported "no valid JSON". That surfaced as "unexpected response", so an outage looked like the model giving bad output.

**What changed:**

- The model chain moved to providers that answered: DeepInfra 14B, then DeepInfra 32B, then Scaleway 235B.
- A provider error now stops at once with "LLM provider unavailable" instead of four useless retries.
- Users see "The AI service is temporarily unavailable" for outages, so the message matches the cause.
- A test checks that provider errors are never reported as JSON errors.

## Fix 2 — A faster, sturdier model chain (`b82c285`)

The main model is now Qwen3-235B-Instruct on Scaleway, which answered 2–4 times faster than the old one in testing and doesn't time out.

**The problem after Fix 1.** The site worked again, but each analysis took 90–150s in production. The logs showed DeepInfra's Qwen3-14B timing out after 60s five times in one test run. Each timeout added a full minute before the backup model was tried. Once, both DeepInfra models timed out and only Scaleway answered.

**Why 14B was slow.** Qwen3-14B is a "thinking" model: before every answer it writes hidden reasoning, which Wraith throws away. A 500-word explanation costs far more tokens than it shows.

**The benchmark.** Two runs per model on Wraith's real steps: reading a scenario (parse) and writing an explanation.

| Model and provider | Parse (s) | Explain (s) | Result |
| --- | --- | --- | --- |
| Qwen3-235B-Instruct · Scaleway | 8, 8 | 10, 10 | Chosen as main model |
| Llama-3.3-70B · Together | 6, 5 | 15, 15 | Second backup |
| Qwen3-Next-80B · DeepInfra | 10, 6 | 18, 8 | First backup |
| Qwen3-14B · DeepInfra (old main) | 9, 7 | 19, 20 | Replaced |
| Qwen3-235B · DeepInfra | 48, 35 | 58, 39 | Too slow on this provider |

**What changed:**

- New chain: Qwen3-235B-Instruct (Scaleway), then Qwen3-Next-80B (DeepInfra), then Llama-3.3-70B (Together). Each step is a different provider, so one provider failing can't take the site down again, which is what happened in Fix 1.
- Timeout raised from 60s to 90s, so a slow but working answer is kept, not thrown away.
- Timeout warnings now name the error (they used to log `failed: ;` with nothing after it).

**Example:** in the local end-to-end test of all 24 examples, every request was answered by the main model; no backup was needed.

## Fix 3 — Every example gets the right game type (`6b0bd42`)

All 24 examples now classify correctly and none crash, up from 19 correct, 4 wrong and 1 crash.

**The underlying problem.** Many examples matched no rule at all. They dropped to a keyword guess with about 0.3 confidence, so an AI tie-breaker picked the type. Its list of choices often didn't include the right answer, and it could answer differently each time. That's why *"Classmates group project"* came back as Stag Hunt in one run and Prisoner's Dilemma in the next. Replaying the rules on 72 saved parses (3 per example), 21 were wrong before the fix and 0 after.

| Example | Before | After | Root cause and fix |
| --- | --- | --- | --- |
| Teammates prepare or wing it | Prisoner's Dilemma | Harmony | The payoff check looked for phrases like "both help", but the model writes outcomes as `"Prepare, Wing it"`. Wraith now builds the 2×2 payoff table and reads its shape. Preparing pays more whatever the other does (500 > 400, 100 > 0), so there is no dilemma. |
| Two friends help with move, Two firms pricing | Prisoner's Dilemma by luck, via the tie-breaker | Prisoner's Dilemma from the payoff table | Same fix. Now decided by the numbers (temptation 300 > reward 200 > punishment −50 > sucker −100), not by chance. |
| Three classmates volunteer | Crash: 500 error "LLM solver does not support volunteer_dilemma" | Volunteer's Dilemma, solved | The solver for 2-player matrices can't do 3 players, and the fallback solver had no path for this type. Added a Nash-equilibrium path for 3+ player games. |
| Four roommates internet bill, Farmers shared irrigation | Public Goods by luck, via the tie-breaker | Public Goods from the rules | The rule only knew words like "contribute" and "collective". It now also matches "fund", "pay", "bill" and "maintenance". It also used to be solved with the Shapley value, which is for dividing a joint gain and is wrong for a contribute-or-skip game. |
| Classmates group project | Prisoner's Dilemma or Stag Hunt (varied) | Stackelberg (leader and follower) | Marcus sees Priya's choice before deciding, so it's a sequential game. No rule covered a sequential game without trigger words. Such games now go to backward induction. |
| Two friends cheap talk before party | Trust Game | Cheap Talk | "Trust" plus "send" triggered the trust-game rule. The cheap-talk rule now recognises "no cost to saying", "privately knows" and "tell the truth". |
| Two gas stations daily price | Prisoner's Dilemma (one-shot) | Repeated Prisoner's Dilemma | "Every single day" didn't match the pattern `every (day\|week\|…)`. Fixed, and the parser's own "repeated" timing now raises confidence. |

**One safeguard for the future:** if the tie-breaker is ever used, the rules' own pick is now always one of its choices.

## Fix 4 — Engine audit: does the answer match the game? (14 Oct)

Fix 3 made every example get the right *type*. This audit checked the next step: whether each solver's *answer* is correct for that type. All 24 examples were run through classify → solve → verify and every result was checked by hand. The main finding: several solvers filled gaps with invented numbers (zeros, a default value of 50, a made-up surplus of 50) and still reported the result as verified with full confidence, against the project's own rule that the AI must not guess missing data.

**Answers before and after:**

| Example | Before | After | What was wrong |
| --- | --- | --- | --- |
| Salary negotiation | Salary $116,000; employer ends at −$6,000 | Salary $100,000; employer +$10,000 | Bargaining power came from the ratio of fallback values (capped at 90/10), counting leverage the fallback values already capture. Now the standard 50/50 Nash split, moved at most 10% by cues that name a player. |
| Roommate couch | You $10, Jamie $140 | You $50, Jamie $100 | Same double counting. |
| Vendor contract | 108,027 / 95,023 | Price about $101,500, the middle of the $95,000–$108,000 deal zone | With no agreement payoffs the solver invented a surplus of 50. |
| Cheap talk before party | "Say up for it / suggest party", 0 / 0, marked verified | Truthful equilibrium: Sam says how they feel, Jordan follows the message | No payoffs were parsed; missing outcomes were filled with 0. Now handed to the AI fallback, which says so. |
| Job signaling | "Get certified / offer low wage", 0 / 0 | Separating equilibrium: certify, high wage if certified | Only 2 of 4 outcomes parsed, the rest were zeros. Now handed to the AI fallback. |
| All-pay grant contest | Bids 22,222 / 18,000 / 14,222 | NexGen bids at random between $0 and $90k (average 45,000); Omega stays out 10% of the time (average 40,500); Delta stays out | Rivals' values were read as −90,000 and −80,000, and the formula gave half the correct bid. With values known to all, the standard answer is this mixed equilibrium. |
| Three friends subscription | 20 / 15 / 10 (each person's value) | Pay 18.33 / 13.33 / 8.33 of the $40 | The question is how to split a cost; the solver returned each person's value. Now each pays their value minus a fair share of the surplus, and payments add up to the cost. |
| Classmates tool cost | 35 / 30 / 25 | Pay 19.17 / 16.67 / 14.17 of the $50 | Same. |
| Weekend plans (repeated) | Both bail | Both show up, which holds if each values next week at least 29% as much as this one | The type said "repeated" but the answer ignored repetition. Now reports the cooperation threshold, plus the one-week outcome. |
| Gas stations (repeated) | Both price low | Both price high, if each values tomorrow at least 51% as much as today | Same. |
| Trust game | Correct only by coincidence (all zeros, first option) | Send $0, return nothing: Riley $10, Morgan $0 | Payoffs are now built from the rules ($10, tripled). |
| Three classmates volunteer, farmers | Solved by the AI | Exact: volunteer with probability 42% (= 1 − √⅓); all farmers contribute | New exact solver for 3+ player games. |
| Joint venture | Shapley split only | Same split, plus "in the core: no pair would gain by leaving" | The scenario asks about stability; the check existed but was never used. |

**Verification fixes.** Sequential games were checked as if both moved at once, which wrongly rejects a first mover's commitment advantage; they are now checked by backward induction. Mixed equilibria were checked with probabilities rounded to 2 decimals, so a correct ⅔–⅓ mix was reported as failed; exact probabilities are now kept. Pure equilibria of 3+ player games are now checked instead of skipped.

**Crashes found by the live run.** A local run of all 24 examples against the real AI model found two 500 errors, now fixed:

- Job signaling and cheap talk: once the solver stopped inventing their payoffs, the AI fallback had no path for signaling games. It now solves them as perfect Bayesian equilibria, and a test checks that every game type a solver can refuse has an AI fallback.
- Two more paths with no fallback were found by tests and fixed: games whose payoffs always add to the same non-zero total (now solved as zero-sum), and games bigger than 2×2 with no pure equilibrium, like rock-paper-scissors (now solved by support enumeration).

**Classification.** A complete 2×2 payoff table now outranks keyword rules. Before, a Prisoner's Dilemma with outside options filled in by the parser became Nash bargaining, one worded as an "alliance" became a coalition game, and a weekly stag hunt became a repeated Prisoner's Dilemma. Keyword traps were also removed: "market" alone no longer means entry deterrence, "bid" no longer matches "forbidden", "pool" and "degree" no longer suggest job signaling, and an outside option alone no longer means bargaining.

**Results:**

- 21 of 24 examples are solved without the AI on the saved parses. The other 3 lack payoffs a correct answer needs, so they go to the AI fallback with the reason stated.
- 72 saved live parses (3 per example): 60 solved exactly, 12 handed off with a reason, 0 failed checks.
- Live local run of all 24 examples: all answered, no errors after the fixes above.
- Tests: 119 → 649. They include 26 tests pinning every example's answer, about 490 property tests (solvers checked against brute force on random games: pure and mixed Nash, backward induction, Shapley axioms, 3+ player equilibria, bargaining rationality), and a set of misleading-wording cases for the classifier.

## Fix 5 — Suggestions 7–10, any-input classification, visualizations, docs (14 Oct)

**Suggestions implemented:**

| # | Suggestion | What was built | Result |
| --- | --- | --- | --- |
| 8 | Parser describes rules, not long lists | Three optional parse structures: a group payoff rule (payoff by own choice and the total number choosing an action), price limits (buyer maximum, seller minimum) and signaling types. Incomplete ones are dropped, never fatal. Solvers and classification use them. | The farmers and internet-bill parses are now right without any correction. Group games, price talks and signaling games are solved exactly. |
| 9 | Sender types for signaling games | New exact solver for perfect Bayesian equilibria (every pure one, with beliefs), its own verification, and classification by payoffs: if the message never changes the sender's payoff, it's cheap talk. | Cheap talk and job signaling are now exact and verified. Before, they used the AI fallback. |
| 10 | Show when the AI computed the answer | The API sends `solver_type` and the reason. The results page and the PDF export show "AI estimate, not verified" instead of a trust badge. | The export used to show "Verified" for skipped checks. That is fixed too. |
| 7 | Check parsed payoffs against the text | A second AI pass that recomputes every number from the text and accepts only quote-backed corrections. | **Measured and switched off by default.** On 62 live scenarios it changed correct numbers about as often as wrong ones: swapped players, sign flips, $k units. It is available as `WRAITH_PAYOFF_AUDIT=warn` (flags only) or `fix` (experimental). Suggestion 8 fixed the parse errors this was meant to catch. |

**Classification for any user input.** 38 new scenarios in varied styles cover every game family: terse, typos, Spanish, misleading words ("deal", "alliance", "market"), payoffs described only in words, a vague request and a non-game question. Together with the 24 examples, each was parsed live and classified:

| Round | Correct | Solved exactly | What changed before it |
| --- | --- | --- | --- |
| 1 | 54 / 62 | 52 | — |
| 2 | 61 / 62 | 59 | Rules now read payoff structure: coalition values, group-rule shape (volunteer / minority / commons), cheap-talk wording, second-price phrasing. Half-filled structures no longer break the parse. |
| 5 (final) | 61 / 62 | 58 | "Total" counting in group rules; plain-number values (the model was writing `30000 - 5000 * 2` inside JSON, which failed the commons case); payoff-based repeated and trust-game detection |

The one "miss" is the non-game question ("What is the capital of France?"), which now gets a clear "not a strategic decision" message (HTTP 422). A vague request ("conflict with my boss") with no numbers now asks for detail instead of guessing a game type. Both are input problems, so they return 422; the site retries 5xx errors and would otherwise repeat the AI calls. Final end-to-end API run: **24/24 examples correct, 0 errors, all solved exactly (no AI fallback), 14 verified and 10 not applicable** (cost splits, auctions and repeated-game cooperation are not single-cell equilibria).

**Visualizations, tested one by one.** Every game type was rendered on the real results page (39 cases: the 24 examples and 15 synthetic games covering the other types). Each was screenshotted before and after the fixes.

| Problem found | Where | Fix |
| --- | --- | --- |
| Equilibrium cell labelled "★ Best outcome" | Every matrix (in the Prisoner's Dilemma it is the bad outcome) | Labelled "Equilibrium", "One-round equilibrium", "Sustained by repetition" or "Backward-induction outcome" |
| Only one of several equilibria marked | Chicken, stag hunt, coordination, battle of the sexes | Every pure equilibrium marked; no single-equilibrium payoff bar when there are several |
| 3-player matrix showed 40/40 in every cell | Volunteer, public goods, commons | Replaced by "Your payoff by what the others do", built from the full payoff table |
| Bars of −50 drawn as stubs hanging from −48 | Any negative payoff | Axis always includes zero |
| Game trees read payoffs from the raw parse: empty leaves, 33-leaf trust tree, code pills (S1, R2) | Sequential and signaling games | Trees built from the solver's own payoffs; real action names; best replies off the path shown; "Stay out" drawn as a leaf; payoff order stated; large trees trimmed with a note |
| Signaling "beliefs" were 100% / uniform over *messages* (meaningless) | Signaling trees | Chance → type → message → response tree with real posterior beliefs; no beliefs shown without types |
| Agreement ★ drawn off its own "frontier" | Salary negotiation | Frontier is the full split line; offers in the scenario shown as points |
| Bids titled "Bidder Surplus" / "Expected Bidder Payoffs" | All auctions | "Equilibrium bids" / "Expected bids" |
| Repeated games: one flat line | Weekend plans, gas stations | "Why cooperation can last": cooperate vs cheat-once vs never, with the crossover round |
| Cost total called "Grand coalition value"; false "values don't add up" warning on voting power | Cost sharing, voting | "Total cost" / "Total voting power"; rounding fixed |
| Bargaining "Rubinstein Split" (the solver uses the 50/50 Nash split); a tree contradicting the solved model | Bargaining | "Agreed split"; tree removed; agreement price shown in the outcome text |
| All-zero bar charts; generic bars with raw ids ("player_1") added by the page | Matching pennies, repeated games | Not drawn |

**Docs removed.** 16 docs that were finished plans, one-off reports or superseded evaluations, 3 completed editor plans, 7 empty spec stubs and 38 old diagnostic outputs were removed. Git history keeps them all. Links to them were updated, the docs index lists what remains, and the diagnostic output folder is now ignored.

**Tests:** backend 649 → 796, frontend 98 → 101. New suites cover the parse structures, the signaling solver, the payoff check modes, arithmetic in model JSON, every visualization family (`test_visualizations.py`), and classification of all 60 live parses with the rules alone (`test_live_parse_classification.py`).

## Fix 6 — All models on DeepInfra (14 Oct)

Every model now runs on DeepInfra. Scaleway is no longer used because it charged about 8 times DeepInfra's price for input text.

| Order | Model | Price per 1M tokens (in / out) |
| --- | --- | --- |
| Main | Qwen3-Next-80B-Instruct | $0.09 / $1.10 |
| Backup | Qwen3-235B-Instruct-2507 | $0.09 / $0.55 |
| Third | Qwen3.5-9B | $0.10 / $0.15 |

An analysis uses about 14k input and 2k output tokens. That's about $0.0035 on the main model, against about €0.015 on Scaleway.

**Qwen3.5 thinking.** Qwen3.5-9B writes hidden reasoning before every answer and ignores the `/no_think` switch that Qwen3 models obey. The backend now turns this off with `chat_template_kwargs: {"enable_thinking": false}`, sent only to Qwen 3.5 and later. Live check: with the switch the test call took 2.2s for 11 output tokens; without it, 17s for 225 tokens.

**Parse fixes found by the live test.** The new main model failed 2 of 62 scenarios that the 235B model handled:

- **Unknown amounts.** For "how much should I offer?", it wrote the payoff as the letter `"x"`, which failed the whole parse. The prompt now says to leave out a payoff that has no number. A payoff written as a symbol or formula is dropped with a warning; it no longer fails the parse.
- **Large groups.** For "100 people decide whether to go to a bar", it listed all 100 players and ran out of output tokens, then retried the same thing 4 times (130s). Groups of more than 10 now get 3 representative players, with the rule written in words. The group payoff rule is limited to 3–10 players, because the exact solver checks every combination of choices.

**Live results (Qwen3-Next-80B alone, no backup):**

| | Qwen3-235B (Scaleway, before) | Qwen3-Next-80B (DeepInfra, now) |
| --- | --- | --- |
| 62 varied scenarios classified correctly | 61 | 62 |
| Median parse time | 13.3s | 4.3s |
| 24 site examples, full pipeline (local server) | 24 / 24 | 24 / 24, all solved exactly and verified |

The 100-person bar scenario gives no numbers, only "fun" versus "too crowded". The 235B model answered it with an unverified AI estimate under the wrong game type (public goods). Now the analyzer asks the user for the payoffs instead.

**Tests:** backend 796 → 808. New tests cover:

- the thinking switch, including a mocked chain where the first two models fail
- a guard that every model in the chain is on DeepInfra
- dropping symbolic payoffs

The live-parse fixtures were regenerated from the new main model.

## Fix 7 — Input, reading check and accuracy (14 Oct, branch `ux-reading-and-accuracy`)

A live test with three new scenarios (tenant, parking, streetlights) found a blocked input and two wrong answers marked "Verified". All eight suggestions from that evaluation are implemented.

| # | Change | What users see |
| --- | --- | --- |
| 1 | The injection filter matches phrases ("ignore previous instructions"), not single words | "He can ignore it" or "disregard sunk costs" no longer get rejected; a real injection gets a message naming the phrase |
| 2 | "Check our reading": every number taken from the text, editable; `POST /analyze/{id}/reading` re-solves with no AI call | A misread number can be fixed in place; the explanation is marked as written for the old numbers |
| 3 | The model can list amounts (a fee, a cost, a fine) instead of adding them up, and give a group rule as cost plus threshold; code builds the table | Parking and streetlights now come out right in every live run (3 of 3 and 6 of 6) |
| 4 | The "missing details" dialog only opens when the text has no numbers, and timing is optional | Before, it opened for 21 of the 24 site examples |
| 5 | Other stable outcomes are listed; group games lead with "agree who does what" | "Agree in advance: 3 of 5 go" instead of "go 79% of the time" |
| 6 | Clear labels: "Sequential (Leader–Follower)", "Outguessing Game" (new rule: no stable pure choice and not zero-sum), "Recommended move", "Maths checked"; "ahead by" removed; tie-breaker confidence capped at "Moderate" | No "Chicken, High match" on an inspection game |
| 7 | Bar value labels (0 included), tree nodes no longer cut off, plain matrix notes, full chart subtitles | Charts readable without hovering |
| 8 | Realistic placeholder; example cards describe the situation type | — |

**Found while testing:**

- The matrix solver filled incomplete 2×2 tables with "standard textbook payoffs" and marked the answer exact and verified. That fallback is removed (solver, zero-sum solver and charts); such cases now get the AI fallback, labelled as an estimate. None of the 84 real parses used it.
- The N-player solver preferred "everyone does the same" even when that was the worst stable outcome (streetlights: all stay home, 0 each). It now picks the better outcome for the group.
- Mixed strategies were shown as `mix(0.75, 0.25)`; now "Pay 75% of the time, otherwise Evade".
- Informational notes no longer appear in the "Analysis Warnings" banner.

**Prompt changes were measured live** (Qwen3-Next-80B): the corpus is 62/62 (one run had a single miss on a bargaining case, 6/6 on re-test). The amounts instructions first lowered cost-sharing to 3-4 of 6 exact; they are now left out for "split a shared cost" scenarios, which are back to 24 of 24.

**Tests:** backend 808 → 845, frontend 101 → 107.

## Fix 8 — Open deploy suggestions 1, 2, 4, 5, 6 (14 Oct)

| # | Suggestion | What was built |
| --- | --- | --- |
| 1 | Keep one server running | `min_machines_running = 1` in `backend/fly.toml`. The first visitor no longer waits for the server to start. |
| 2 | Store results for the examples | The frontend sends `example: true` when the text is an unedited site example. The backend stores that first result for a week. Later visitors get it straight away (no AI calls), each under a new `analysis_id`, so "Check our reading" still works for each visitor. Edited examples and visitors' own scenarios are never shared. The store is in memory and is emptied by each deploy. |
| 4 | `/health` really tests the AI | It reports the outcome of the latest real AI call (a success counts for 5 min, a failure for 1 min). When that is older, it sends a 5-token probe (8s limit, one at a time). `llm.last_error` names the cause, e.g. a 402 when credits run out. It still answers 200, so an AI outage doesn't restart the server. |
| 5 | Fix the local test setup | The pin (`httpx<0.27`) was already in `requirements.txt`; the local install had drifted to 0.28. With 0.26 installed, the route tests ran but got 401: the app loads the developer's `.env`, and its API key turned on auth. The test client now runs without keys. All 45 route tests pass. |
| 6 | Cap the wait per AI call | New `HF_TOTAL_TIMEOUT` (120s) covers one call across the whole model chain. Each model gets `HF_TIMEOUT` (90s) or the time left, whichever is less, and models not reached are skipped. Before, 3 × 90s could reach the 300s request limit. |

**Not done in this round:**

- **3 (streaming)** changes how a result reaches the page: results first, explanation after, through a new streaming endpoint. That also touches the results page, the PDF export and the example store.
- **11 (large groups) and 12 (multi-stage trees)** both need parse prompt and schema changes. Those are judged with repeated billed live runs.
- **13** needs nothing this round: no prompt or model change was made.

**Tests:** backend 845 → 900 (the 45 route tests now run, plus 10 new tests), frontend 107 → 109.

## Fix 9 — Large groups (suggestion 11, 14 Oct)

Before, a scenario with more than 10 people (a 100-person bar, a town) was parsed as 3 stand-in players with the rule written only as text. The exact solver couldn't use it: the bar scenario got "not enough detail", and others went to the AI fallback.

| Part | Change |
| --- | --- |
| Parse | The 3 stand-in players stay, but `group_payoff_rule` now describes the whole group: `group_size` (e.g. 100) and the rule as amounts. A new amount covers crowding: `crowd_limit` / `crowd_amount` apply to those who chose the counted action when more than the limit did (a full bar, a jammed road). Code expands the amounts into every head-count. An unusable size (2, "many", over 10,000) is ignored, not fatal. |
| Prompt gate | Only scenarios that mention a group of 11 or more ("100 people", "5,000 residents", "hundreds of commuters"; years like "in 2026 students" excluded) get the new instructions and schema fields. Checked against a saved copy: the prompt and schema for all 24 examples and the rest of the corpus are unchanged, character for character; only the bar scenario's changes. |
| Solver | Solved by head-count rather than by listing every combination (2^100 for the bar). "k of N choose X" is stable when neither group gains by switching alone. The symmetric mixed answer is solved over a binomial distribution of the others. A town of 10,000 solves in under half a second. The headline follows the same rule as small groups: everyone doing the same thing, unless an agreed split is better for the group. |
| Verification | Rebuilds the head-count payoffs from the parse and checks both switches (pure) or equal average payoffs (mixed). |
| Classification | The rule's shape is judged for the whole group, so the bar is a minority game and a 50-neighbour repair is a volunteer's dilemma. |
| Results page | Leads with the plan ("Agree in advance who does what: 60 of 100 choose 'Go', 40 of 100 choose 'Stay home'"). Payoffs are shown per group ("60 of 100": 10). The incentive chart shows at most 21 head-counts, always including the two around the answer. A note says the listed players stand in for the group. |

Example: 100 people; going pays +10 unless more than 60 go, then −10; staying home pays 0. Answer: 60 go, 40 stay home. A goer would drop from 10 to 0 by staying home. A stay-at-home who switched would make 61 goers and get −10. Without coordination, each goes 60% of the time.

**Not yet measured live.** Whether the model fills `group_size` and the amounts reliably needs repeated billed runs on large-group scenarios. Until then, the bar case in the live-parse fixtures still holds the old parse (it asks for detail).

**Tests:** backend 900 → 927 (27 new in `test_large_groups.py`).

## Fix 10 — Examples in everyday words, payoffs that aren't money (15 Oct)

The 24 site examples read like textbook exercises. They used theory terms (BATNA, surplus, Vickrey, all-pay, cheap talk), did the analysis in the question ("$750 minus $600 = $150 surplus"), priced feelings in dollars ("$400 in comfort value", "$80 of enjoyment") and asked for facts a user can't know (a supplier's costs, a rival's profit). All 24 were rewritten:
- **Wording:** everyday words, with only facts the person would know.
- **Money:** only where money is real (prices, bills, wages, fares).
- **Other outcomes:** rankings ("best for me… worst"), ratings out of 10, grades or minutes.
- **Theory terms:** none, and no hints at the answer.

The two group examples are now exactly solvable too.

| Area | Change |
| --- | --- |
| Parse prompt | Outcomes that aren't money: stated ratings, grades and minutes are used as given; word rankings get 0–10 in order (unit "rank"). A worked example of who-chose-what for rankings (give vs. receive help). The narrator ("I") is `player_1`, labelled "You". Auctions list only stated values and no invented "Spend high/low" tables. Shared costs are minus what each group would pay. In a job offer the employer is the buyer. A shared gift card is not a price negotiation. Two new built-in examples: a shared-cost split and a cheap-talk message. |
| Signaling, code for math | A signal before a payment gives `signaling.amounts` (worth per type, pay per response, message costs), and code computes every payoff: sender gets pay minus cost, receiver loses the pay–worth gap. Cheap talk gives `amounts.by_type_response`, copied to every message. Any amount not stated in the scenario text is rejected (the model had copied an example's $25,000). A table where the receiver's payoff depends on the message is dropped as misread. |
| Classification | Repetition wording: "every Friday/morning", "day after day", "for as long as". All-pay: "whatever we spend is gone whether we win or not", "the most spent". Second price: "second-highest", "eBay", "proxy bid". |
| Solvers | Auction: "worth $500 to me" goes to the player labelled You/Me, not the first one listed. Cost games (all group values ≤ 0) report payments ("Pay your Shapley cost share", the "Fair Cost Split" chart). Sequential: when the follower's reply changes nothing on the chosen branch, the reply they make where it matters is shown ("Do not invest / Keep all $3,000", not an arbitrary "Pay back"). |
| Wording users see | No "BATNA" in errors, sliders, assumptions or the negotiation template. The explanation prompt uses the scenario's own units and never puts "$" on ratings or rankings. The "missing table" error says rankings and ratings work. |

**Live checks** (DeepInfra, metered from token usage, $0.61 in total; cap $1):
- **Final prompt:** 48 of 48 example runs correct (24 × 2). The full set before the last signaling changes was 70 of 72, and both misses were the cheap-talk example, fixed since.
- **Every example** is now solved exactly, none by the AI fallback (before, 3 were AI estimates).
- **60-case corpus:** 59 of 60 acceptable, as before (the centipede goes to the AI by design). The vendor contract and three-friends subscription now match their hand-checked answers. The 100-person bar game, given in words only, is now solved: 60 go, 40 stay home.

**Known limits:**
- The old certificate scenario never says what certification costs a weaker candidate. The model then assumes the same $2,000 cost for both, and the answer rests on that.
- The gift-card split prints as a price ("You would pay at most 200…"). The numbers ($100 each) are right.

**Tests:** backend 927 → 946. New: `test_plain_language.py` (17 tests). Rewritten for the new examples: `test_engine_outputs.py`, `test_example_classification.py` and three visualization tests. Corpus fixture regenerated as `live_parses_2026-10-15.json`. Frontend: 109 of 109.

## How the system works, start to end

```mermaid
flowchart TD
    U[User types a scenario] --> P["1. Parse (AI): players, actions, payoffs,<br/>timing, fallbacks + optional rule / price / types"]
    P --> A{"Optional payoff check<br/>(off by default)"}
    A --> C["2. Classify (rules): payoff structure first,<br/>then wording; AI tie-breaker only if unsure"]
    C -->|no numbers and no match| X["422: ask for more detail"]
    C --> S["3. Solve (exact solver for the family)"]
    S -->|data missing| L["AI fallback, labelled<br/>'AI estimate, not verified'"]
    S --> V["4. Verify (check that fits the concept)"]
    L --> V
    V --> E["5. Explain (AI): assumptions + explanation"]
    E --> Z["6. Visualize from the solver's model<br/>+ results page"]
```

1. **Parse.** The AI turns the text into players, actions, payoffs (every combination, both players), timing, information and fallback values. When they apply, it also produces a group payoff rule, price limits or the sender's private types. Incomplete extras are dropped.
2. **Classify.** Rules run in priority order. A complete payoff table decides first (by its shape: T > R > P > S is a Prisoner's Dilemma and so on), then coalition values, group-rule shape and signaling payoffs, then wording. A confidence below 0.6 calls the AI tie-breaker, unless the parse has no numbers at all, which returns "not enough detail".
3. **Solve.** Each family has an exact solver:
   - matrix games: every pure equilibrium, plus mixed and repeated-play cooperation
   - bargaining: the Nash split, price zones and the ultimatum game
   - sequential games: backward induction
   - signaling: perfect Bayesian equilibria
   - 3+ player games: pure and symmetric mixed equilibria
   - auctions: private or known values
   - cooperative games: Shapley value, cost shares, voting power and the core
   
   A solver never invents missing numbers. It refuses with a reason, and the AI fallback answers, clearly labelled.
4. **Verify.** The check matches the solution concept: Nash deviation (2 or N players), indifference for mixed play, backward induction, perfect Bayesian conditions, or bargaining feasibility. Other concepts are marked "not applicable".
5. **Explain.** Two AI calls write the assumptions and the explanation from the solved result.
6. **Visualize and show.** Charts are built from the same model the solver used, then the page shows the recommendation, a trust badge, the charts, the explanation and the what-if sliders.

## Where each fix sits

```mermaid
flowchart TD
    A[Scenario chosen] --> B["Parse (AI model)"]
    B --> C["Classify (rules)"]
    C --> D{"Confidence 0.6+?"}
    D -- "0.6 or above" --> E["Solve (game solver)"]
    D -- "below 0.6" --> T["AI tie-breaker<br/>now always offered the rules' own pick"]
    T --> E
    E --> V["Verify (checks)"]
    V --> F["Explain (AI model)"]
    F --> G[Result shown]
    B -.- F12["Fix 6: Qwen3-Next-80B, backups Qwen3-235B<br/>and Qwen3.5-9B, all on DeepInfra;<br/>outages reported as 'AI service unavailable'"]
    C -.- F3a["Fix 3: 2x2 payoff table; new wording for public goods,<br/>cheap talk and repeated games; leader-follower fallback<br/>Fix 4: payoff table outranks keywords"]
    E -.- F3b["Fix 3: Nash path for 3+ player games<br/>Fix 4: answers corrected; no invented payoffs;<br/>exact 3+ player solver; AI fallback for signaling"]
    V -.- F4["Fix 4: right check per solution type;<br/>exact mixed probabilities"]
    F -.- F2["Fix 2: timeout 60s to 90s"]
```

Before, 7 of the 24 examples scored below 0.6 and went to the AI tie-breaker, which is why their answers changed between runs. Now every example scores 0.6 or above and goes straight to the solver.

## Worked examples

Three examples whose handling changed most, run through the fixed backend and checked by hand. All three answers are correct.

### 1. Teammates prepare or wing it — now Harmony

Scenario: both prepare = $500 each; one prepares, one wings it = $100 / $400; both wing it = $0.

| Maya \\ Jay | Prepare | Wing it |
| --- | --- | --- |
| **Prepare** | 500, 500 | 100, 400 |
| **Wing it** | 400, 100 | 0, 0 |

- If Jay prepares, Maya gets 500 by preparing vs 400 by winging it.
- If Jay wings it, Maya gets 100 by preparing vs 0 by winging it.
- Preparing is better either way, for both. **Answer: both prepare, $500 each.** There's no temptation to defect, so calling it a Prisoner's Dilemma (as before) gave the wrong advice.

### 2. Classmates group project — now Stackelberg, solved backwards

Priya moves first; Marcus sees her choice and then responds. Grades are (Priya, Marcus).

1. If Priya **leaves the hard part**: Marcus covering gets him 70, slacking gets 40, so he covers. Priya gets **90**.
2. If Priya **does the hard part**: Marcus helping gets 85, slacking gets 90, so he slacks. Priya gets **75**.
3. Priya compares 90 with 75 and leaves the hard part.

**Answer: Priya leaves it, Marcus picks up the slack (90 / 70).** The old result treated both as choosing at the same time and missed that Marcus reacts to Priya.

### 3. Three classmates volunteer — used to crash

Submitting costs the volunteer $20; if anyone submits, everyone gets $60; if nobody does, everyone fails.

- Before: the site showed a server error and no result.
- Now: **one person volunteers ($60 − $20 = $40), the other two wait ($60 each).**
- Check: the volunteer can't gain by stopping (everyone would fail), and a waiter can't gain by also volunteering (they'd pay a cost for nothing). So no one wants to change, which makes it a stable outcome (Nash equilibrium).
- Fix 4 refines this: those three outcomes need the group to agree in advance on *who* volunteers. Without that, the stable pattern is that each volunteers with probability 42%: volunteering pays $40 for sure, and waiting also averages $40 because 1 − (1 − 0.42)² of the time someone else steps up. That is now the headline answer, with the three pure outcomes listed after it.

## Housekeeping and tests

The working tree is clean: every leftover file was committed, deleted or ignored, and 119 tests pass.

| File | Decision | Reason |
| --- | --- | --- |
| `scripts/generate_api_keys.py`, `verify_api_key.py`, `verify_hf_both_tokens.py`, `verify_hf_default_only.py` | Committed | Working helpers for API keys and HF tokens; no secrets inside |
| `install-fly.ps1` | Deleted | A copy of Fly's own installer, no longer needed |

**Docs and config.** The model IDs were updated in `.env.example`, `backend/fly.toml`, the verify scripts and four reference docs (`HF_TOKEN_AND_VERIFICATION.md`, `ENV_VARS_AND_NEXT_STEPS.md`, `RUNNING_ON_MAC.md`, `DEPLOYMENT_ARCHITECTURE_AND_OPERATIONS.md`). Dated deployment logs still mention Nscale and OVHcloud; they were left as historical records.

**Tests.** There were no classifier tests before, which is how these mistakes went unnoticed. Added:

- 24 regression tests, one per example, using real parses from the production model. Each must give the right type with confidence of at least 0.6, so the tie-breaker is never needed.
- 7 unit tests for the payoff-table classifier (Prisoner's Dilemma, Chicken, Stag Hunt, Harmony, Battle of the Sexes, Matching Pennies, action order).
- 4 tests for the 3+ player solver path (one per game type), plus 1 for honest provider errors.

Result: **119 passed**. The 45 errors in `test_api_routes.py` are a local library version mismatch (Starlette vs httpx), not a code fault.

## Suggestions before redeploying

Nothing blocks the deploy; these changes would make the site faster and more reliable. Recommended before deploying: 1, 4 and, for instant examples, 2. Items 7–10 came from the engine audit (Fix 4) and are now done (Fix 5); 11–13 are new.

| # | Suggestion | Evidence | Effort | When |
| --- | --- | --- | --- | --- |
| 1 | Keep one backend server always running (`min_machines_running = 1`) | `fly.toml` lets Fly stop the server when idle; it was `stopped` when checked, so the first visitor waits for it to start | One line; small monthly cost | **Done** (Fix 8) |
| 2 | Store results for the 24 examples | Examples are fixed text and now classify the same way every run; each takes ~40s and 3 AI calls | Small backend change | **Done** (Fix 8) |
| 3 | Stream the explanation as it is written | Explanation step averaged 23.6s (max 58.8s) of blank waiting; a streaming function exists but the site doesn't use it | Frontend + backend | After deploy (open) |
| 4 | Make `/health` actually test the AI | During the outage `/health` still said `healthy`: it remembers the first success and never checks again | Small | **Done** (Fix 8) |
| 5 | Fix the local test setup | 45 API route tests can't run locally (Starlette / httpx version mismatch), so that part wasn't checked | Dependency pin | **Done** (Fix 8) |
| 6 | Cap the total wait per analysis | 3 models × 90s timeout = up to 270s for one AI call, close to the 300s request limit | Small | **Done** (Fix 8): 120s per call |
| 7 | Check the parsed payoffs against the scenario | The engine is now only as accurate as the parse, which is the largest remaining source of error. Farmers: skippers were given −$200 when three others contribute, but the text implies +$200. One couch parse ignored the $600 price. Vendor parses switch SupplyCo's fallback between its $95,000 cost and $0. | Medium: a short second AI pass that recomputes a few outcomes from the text and flags disagreement | **Done, measured, off by default** (see Fix 5): auto-correcting with the same model was unreliable; `warn` mode available |
| 8 | Let the parser describe rules, not long outcome lists | 2 of 3 volunteer parses and 2 of 3 internet-bill parses left out some outcomes, so the exact solver had to hand off to the AI. For group games, one rule ("pay-off by own choice and how many others contribute") is short and complete. For price negotiations, add explicit buyer-maximum and seller-minimum fields. | Medium (parse prompt and schema; regenerate test fixtures) | **Done** (Fix 5) |
| 9 | Add private types to the parse for signaling games | Cheap talk and job signaling always go to the AI because the parse has no types (good or bad mood, high or low ability) or their odds. With them, an exact solver is possible, as for every other family. | Medium–large | **Done** (Fix 5): exact perfect Bayesian solver |
| 10 | Show when the AI computed the answer | When the AI fallback answers, the results page shows no badge, which looks the same as a skipped check. The backend knows (`solver_type = llm_fallback`) but doesn't send it. | Small (one API field, one badge) | **Done** (Fix 5), including the PDF export |
| 11 | Represent large groups, not 5 named players | A 100-person "bar attendance" scenario is cut to 5 players by the parse schema, so its payoff rule doesn't fit and the AI fallback answers | Medium: a "population size" field and the same payoff-rule solver | **Built** (Fix 9); live parse check pending |
| 12 | Multi-stage trees (centipede, multi-round offers) | The tree solver handles one move each; a 4-stage take-or-pass game goes to the AI fallback | Medium | Later |
| 13 | Refresh the live-parse fixtures with every prompt or model change | `test_live_parse_classification.py` pins classification on real parses from 14 Oct; a new prompt or model makes them stale | Small (rerun the live script, commit the JSON) | With each parser change |

Per-step timings from the local test of all 24 examples (3 requests at a time, so single requests should be faster):

| Step | Average | Slowest |
| --- | --- | --- |
| Parse (1 AI call) | 14.7s | 29.6s |
| Assumptions + explanation (2 AI calls, one after another) | 23.6s | 58.8s |
| Classify + solve (no AI) | under 1s | 4.1s |

An alternative to streaming (3) is running the assumptions and explanation calls at the same time. It saves one call's wait, but the explanation would no longer use the AI-generated assumptions.

## Status

Fixes 1–5 were deployed on 14 Oct (`be033a4`); all 24 examples passed on the live site. Fix 6 was deployed in `33ccede`. Fixes 7 and 8 are deployed together after this report is committed.

On 14 Oct the Hugging Face account ran out of inference credits, and every analysis failed with "AI service unavailable" (HTTP 402 from the router). Credits were added the same day. With Fix 8, `/health` would have reported that outage within a minute (`llm.last_error`).

- [x] Live test of each DeepInfra model, the 62-scenario corpus and the 24 examples through a local server
- [x] Deploy Fix 6 to Fly; `/health` lists Qwen3-Next-80B on DeepInfra first
- [x] Deploy Fixes 7 and 8 to Fly (`a683fcb`); the frontend deploys from `master`
- [x] Confirm `/health` shows `last_error` and the machine stays running (`min_machines_running = 1`)
- [x] Re-run the 24 examples against the live site: 24/24 returned the expected type, all solved exactly (none by the AI fallback), 12–25s each (19s average, down from ~40s)
- [x] Deploy Fix 9 (`b700ef9`, 14 Oct). It only changes the prompt for scenarios with 11+ people; before, those got "not enough detail" or an AI estimate
- [ ] Measure Fix 9 live on large-group scenarios (repeated runs) and refresh the bar case in the live-parse fixtures
- [ ] Point 3: show the answer before the explanation (option B: two steps, then streaming)
