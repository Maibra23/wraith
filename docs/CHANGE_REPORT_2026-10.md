# Wraith Change Report — Oct 2026

14 Oct 2026

Three commits on 13 Oct 2026 brought the site back from a full outage, replaced a main AI model that kept timing out, and took example classification from 19/24 to 24/24 correct. The outage fix is live; the other two are on GitHub and need one deploy.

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

## Where each fix sits

```mermaid
flowchart TD
    A[Scenario chosen] --> B["Parse (AI model)"]
    B --> C["Classify (rules)"]
    C --> D{"Confidence 0.6+?"}
    D -- "0.6 or above" --> E["Solve (game solver)"]
    D -- "below 0.6" --> T["AI tie-breaker<br/>now always offered the rules' own pick"]
    T --> E
    E --> F["Explain (AI model)"]
    F --> G[Result shown]
    B -.- F12["Fix 1 + 2: Qwen3-235B-Instruct on Scaleway,<br/>backups on DeepInfra and Together;<br/>outages reported as 'AI service unavailable'"]
    C -.- F3a["Fix 3: 2x2 payoff table; new wording for public goods,<br/>cheap talk and repeated games; leader-follower fallback"]
    E -.- F3b["Fix 3: new Nash-equilibrium path for 3+ player games"]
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

Nothing blocks the deploy; these six changes would make the site faster and more reliable. Recommended before deploying: 1, 4 and, for instant examples, 2.

| # | Suggestion | Evidence | Effort | When |
| --- | --- | --- | --- | --- |
| 1 | Keep one backend server always running (`min_machines_running = 1`) | `fly.toml` lets Fly stop the server when idle; it was `stopped` when checked, so the first visitor waits for it to start | One line; small monthly cost | Before deploy |
| 2 | Store results for the 24 examples | Examples are fixed text and now classify the same way every run; each takes ~40s and 3 AI calls | Small backend change | Before deploy, optional |
| 3 | Stream the explanation as it is written | Explanation step averaged 23.6s (max 58.8s) of blank waiting; a streaming function exists but the site doesn't use it | Frontend + backend | After deploy |
| 4 | Make `/health` actually test the AI | During the outage `/health` still said `healthy`: it remembers the first success and never checks again | Small | Before deploy |
| 5 | Fix the local test setup | 45 API route tests can't run locally (Starlette / httpx version mismatch), so that part wasn't checked | Dependency pin | Any time |
| 6 | Cap the total wait per analysis | 3 models × 90s timeout = up to 270s for one AI call, close to the 300s request limit | Small | After deploy |

Per-step timings from the local test of all 24 examples (3 requests at a time, so single requests should be faster):

| Step | Average | Slowest |
| --- | --- | --- |
| Parse (1 AI call) | 14.7s | 29.6s |
| Assumptions + explanation (2 AI calls, one after another) | 23.6s | 58.8s |
| Classify + solve (no AI) | under 1s | 4.1s |

An alternative to streaming (3) is running the assumptions and explanation calls at the same time. It saves one call's wait, but the explanation would no longer use the AI-generated assumptions.

## Status — one deploy left

The live site is working but still runs Fix 1 only; Fixes 2 and 3 are on GitHub and need one deploy.

Live backend check (`wraith-api.fly.dev/health`, 14 Oct): healthy, model chain `Qwen3-14B:deepinfra → Qwen3-32B:deepinfra → Qwen3-235B:scaleway`, timeout 60s. That's the Fix 1 setup.

| | Live now (Fix 1) | After deploy (Fixes 2 and 3) |
| --- | --- | --- |
| Examples that run | 24 / 24 | 24 / 24 |
| Examples classified correctly | About 19 / 24, varies between runs | 24 / 24, the same every run |
| Three classmates volunteer | Server error | Solved |
| Time per analysis | 90–150s (production) | 18–82s (local test) |

After-deploy times come from the local test of all 24 examples; production times will be confirmed after the deploy.

**To deploy:**

```
cd backend
flyctl deploy --dockerfile Dockerfile.flyio --remote-only
```

- [ ] Deploy `b82c285` and `6b0bd42` to Fly
- [ ] Confirm `/health` lists Qwen3-235B-Instruct on Scaleway first, with a 90s timeout
- [ ] Re-run all 24 examples against the live site
