# Wraith

Describe a situation in plain words and see what game theory says about it: which game it is, what each side should do, and why. A language model reads the text. The equilibrium is calculated by ordinary code and, for most kinds of games, checked again by separate code.

**Live site:** <https://wraith-strategies.vercel.app> · **Six solved examples:** <https://wraith-strategies.vercel.app/examples>

![Result for "Help a friend move?": the recommended move is Not help, and the payoff board marks 4 and 4 as the equilibrium](docs/images/solved-example.png)

> The text you enter is sent to a language model outside this project (Qwen models through Hugging Face, served by DeepInfra). Leave out names and other personal details. [What happens to the text](docs/SECURITY.md#what-happens-to-the-text-you-enter)

## A solved example

> My friend Sam and I are both moving on the same weekend, and we could help each other. We each have to decide without knowing what the other will say. Best is getting help without giving any. Next is both helping. Third is neither helping. Worst is helping and getting nothing back. Should I help Sam?

(Shortened. The full text is in the examples.)

**1. Read.** The text ranks four outcomes but gives no numbers, so the model turned the ranking into scores. The site marks such numbers as inferred, and they can be corrected.

| You, Sam | Sam helps | Sam does not help |
|----------|-----------|-------------------|
| **You help** | 7, 7 | 0, 10 |
| **You do not help** | 10, 0 | **4, 4** |

**2. Classify.** Not helping beats helping alone, and both helping beats neither helping: 10 > 7 > 4 > 0. That is a prisoner's dilemma.

**3. Solve.** If Sam helps, you get 10 by not helping and 7 by helping. If Sam does not help, you get 4 and 0. Not helping is better in both cases, so it is a dominant strategy. The same holds for Sam. The only equilibrium is that nobody helps, with 4 each.

**4. Check.** Neither side gains by changing alone: each would fall from 4 to 0.

Helping each other would give both 7. The result shows what happens when the choice is made once and nobody can commit. It is not advice on how to treat a friend.

The other examples cover coordination, an auction, a salary negotiation, a shared taxi fare and signalling. They are calculated by the same solvers and saved with the site, so they open even when the backend is switched off.

## How the mathematics is checked

**On each result.** After solving, separate code tests the solution. For a Nash equilibrium it checks that no player gains by changing alone. It also checks games with turns, mixed strategies, signalling and bargaining. The result then says "Maths checked". Auctions, fair shares in a group and repeated games have no such second check, and those results show no label.

**In the tests.** The backend tests compare the solvers with independent calculations:

| Solver | Compared with | Cases |
|--------|---------------|-------|
| Two players, pure equilibria | Trying every combination of choices | 150 random games |
| Two players, mixed equilibria | Every choice in the mix must pay the same | 60 random games |
| One after the other | The best result the first player can reach, found by trying every path | 120 random games |
| Three or more players | Trying every combination of choices | 40 random games |
| Shapley value | Three of its defining properties: shares add up, no contribution gives no share, and games can be added | 40 random groups |
| Auction with a common value | A simulation in which no bidder gains by changing the bid | 16 combinations of bidders and estimates |

The common value auction uses the textbook model with uniform estimates, where the item is worth the average of all estimates. The bid is estimate × (n − 1)(n + 2) / (2n²). Source: Paul Klemperer, *Auctions: Theory and Practice* (Princeton, 2004), Appendix 1.D.

Another test fails when the saved examples and the solvers disagree.

These checks cover the calculation. They cannot show that the text was read correctly.

## Limits

- **The model can misread a text.** The page lists the numbers it read. Check them and correct them where needed. The game is then solved again without the language model.
- **Scores for wishes are estimates.** When a text only says what is better or worse, the numbers show an order and not money or time. Mixed strategies and averages depend on the exact scores.
- **Some answers are only estimates.** When the solvers cannot handle a situation, the language model may answer instead. Such a result is labelled as an AI estimate.
- **Models leave things out.** The solvers assume that everybody pursues their own goals and understands the game. Trust, fairness and habit count only if they are in the numbers.
- **There can be several equilibria.** The mathematics does not always say which one people will reach.
- **The service is small.** It runs on one machine with a daily limit on calls to the language model. The result for your own text is kept in memory for 60 minutes.
- **It is not legal, financial or medical advice.**

## Run it yourself

You need Python 3.11, Node 20 and, to analyse your own texts, a [Hugging Face token](https://huggingface.co/settings/tokens). The solved examples work without a token and without the backend.

```bash
git clone https://github.com/Maibra23/wraith.git
cd wraith

# Backend, on port 8000
pip install -r backend/requirements-cloud.txt
cp .env.example .env          # then set HF_TOKEN in .env
python run_backend.py

# Website, on port 3000, in a second terminal
cd frontend
npm ci
npm run dev
```

Tests:

```bash
# From the root of the repository
pip install pytest pytest-asyncio
pytest backend/tests

# From frontend
npm test
npm run type-check
npm run lint
npm run build
```

## Documents

- [Architecture](docs/ARCHITECTURE.md): the steps from text to result, and what each folder does
- [API](docs/API.md): routes, answers and error codes
- [Security and privacy](docs/SECURITY.md): what is sent, what is kept and which gaps are known
- [Deployment](docs/DEPLOYMENT.md): the live setup and how to update it

## How AI tools were used

AI coding tools, including Claude Code, helped to write code, tests and documents in this repository. The explanations in the six solved examples were also prepared with an AI tool. Their numbers come from the solvers.

In the revision of December 2026, Claude Code made the changes and the owner of the project decided:

- which parts had to stay as they were: the solvers that were already correct and the design of the payoff board
- which model the common value auction uses, and that a simulation has to show that no bidder gains by changing the bid
- that six solved examples have to open without the backend
- that the term "dominant strategy" stays
- that one warning in an older backend package is closed by a small fix in the code, without updating the packages
- that the leaked keys are replaced and the old branches deleted, without rewriting the history

## Licence

[MIT](LICENSE)
