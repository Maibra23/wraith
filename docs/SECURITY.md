# Security and privacy

This page describes what the code does today, including what is missing. The live setup is in `backend/fly.toml` and `frontend/vercel.json`.

## What happens to the text you enter

1. The browser sends the scenario to the Wraith backend on Fly.io over HTTPS.
2. The backend sends it to a hosted language model through the Hugging Face router. The models in use are served by DeepInfra. One analysis normally makes about three such calls: to read the situation, sometimes to choose between types of game, and to write the explanation.
3. The backend keeps the result in memory for 60 minutes so that the results page can be reopened. It is not written to a database, and a restart clears it.
4. The browser keeps recent results in its session storage until the tab is closed.

What Hugging Face and DeepInfra store is decided by their terms, not by this project. **Leave out names and other personal details.** The text box says the same.

While a result is kept, anyone who has its link can read it. The link contains a random UUID.

An example from the site that is sent unedited has its result kept in memory for up to a week and shared between visitors. Text that visitors write themselves is never shared in this way.

### Usage statistics

The frontend can send usage events to Supabase: a random visitor id, page views, clicks, and the length and word count of the text. The code blocks the fields that would hold the scenario itself. The backend also has code for execution records with a keyed fingerprint of the text, but nothing calls it.

### Logs

No log line writes the scenario text. Some warnings about incomplete payoffs do name the outcomes, players or numbers that were read from it.

### The `privacy_mode` field

The API accepts `privacy_mode`, but it has no effect. It does not keep the text away from the language model.

## Protections in place

| Area | What the code does | Where |
|------|--------------------|-------|
| Access | `/analyze` is open, because the browser calls it directly. Other routes need a key from `API_KEYS`, apart from `/health`. Without keys, production keeps them closed. Keys are compared in constant time. | `backend/src/api/middleware/auth.py` |
| Rate limit | 10 analyses a minute and 100 a day per visitor address on the live service. | `backend/src/api/middleware/rate_limit.py` |
| Cost ceiling | A daily limit on AI requests for all visitors together. | `backend/src/llm/budget.py` |
| Input checks | 10 to 5,000 characters. Text that looks like instructions to the model, heavy repetition and encoded content are refused. | `backend/src/utils/sanitize.py` |
| Prompt boundaries | The text is cleaned and marked as user input before it goes into a prompt. | `backend/src/utils/sanitize.py` |
| The model does not do the maths | Equilibria are calculated by code, and most are checked again by separate code. A result that only the model could give is labelled as an AI estimate. | `backend/src/solvers`, `backend/src/verifiers` |
| Browser access | Requests from other sites are accepted only from the origins in `ALLOWED_ORIGINS`. | `backend/src/api/main.py` |
| Headers | Security headers on the API, and a smaller set on the website. | `backend/src/api/middleware/security_headers.py`, `frontend/vercel.json` |
| Container | The backend runs as a user without root rights. The interactive API pages are off in production. | `backend/Dockerfile.flyio`, `backend/src/api/main.py` |

## Known gaps

- Prompt injection checks look for known patterns. They lower the risk and cannot remove it. A clever text can still make the model misread a scenario, which is why the numbers it read are shown and can be corrected.
- Sessions, rate limits and the daily budget live in the memory of one process. A restart resets them.
- The website sends no Content Security Policy header.
- The dependency audits in CI report warnings but do not stop a build.
- There has been no outside security review or penetration test.
- Some backend packages are older releases with published warnings. The one found to affect this project, a forged `Host` header that opened status pages without a key, is closed by the project's own code in `backend/src/api/middleware/auth.py`. No use of the features behind the other warnings was found.
- Old branches of this public repository contained keys. The branches are deleted and the owner has replaced the keys, but GitHub can still show some of the old commits.

## Secrets

- Keep secrets in `.env` on your own machine (git ignores it), in Fly secrets and in Vercel environment variables. Never commit them.
- `HF_TOKEN` is required. `ALLOWED_ORIGINS` is required in production. `API_KEYS`, `SUPABASE_URL` and `SUPABASE_SERVICE_KEY` are optional.
- Variables that start with `NEXT_PUBLIC_` can be read by everyone who opens the site.
- If a key is ever committed, replace it first. Removing it from the history does not make it secret again.

## Report a problem

Open an issue at <https://github.com/Maibra23/wraith/issues>. Do not put keys, personal details or a working attack in a public issue. Describe the kind of problem and ask for a private channel.
