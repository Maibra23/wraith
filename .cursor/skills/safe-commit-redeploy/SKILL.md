---
name: safe-commit-redeploy
description: Safely commits project changes and redeploys the application with deployment verification. Use when committing and redeploying after frontend, backend, or config updates, when the user asks to deploy or push and release, or when triggering CI/CD for Vercel, Fly.io, or hybrid setups.
---

# Safe Commit and Redeploy

Safely commit changes and redeploy while verifying deployment infrastructure. Prioritizes reliability, minimal risk, and fast execution (80/20). For project-specific deployment layout, CI behavior, and commit style, see [reference.md](reference.md). For scenario-based run-throughs, see [examples.md](examples.md).

## When to Use

- After making frontend, backend, or configuration changes and the user wants to commit and redeploy
- When the user asks to deploy, push, or release the application
- When triggering or validating CI/CD for this repository

## Commit Message Style

In this repository, commit messages must follow the **Wraith commit style** (see the wraith-commit-style skill): imperative subject, optional bullet body, no conventional prefixes (no `feat:`, `fix:`). Do not use conventional commit formatting for this repo.

## Workflow

### Step 1 — Repository validation

- Ensure no unresolved merge conflicts
- Ensure working directory changes are intentional
- Confirm correct branch context
- If on main or production branch: create a feature branch, e.g. `feature/update-description`

### Step 2 — Detect deployment platform

Inspect the repo for deployment configuration. See [reference.md](reference.md) for this project’s layout. In general, look for:

- Vercel: vercel.json, next.config.js (often in frontend)
- Fly.io: fly.toml, Dockerfile (often in backend)
- Supabase: supabase/, .env, migration files

Determine: Vercel only, Fly.io only, or hybrid (Vercel + Fly, optionally with database services).

### Step 3 — Impact assessment

- **Frontend changes** (e.g. React/Next.js, UI) → deploy to Vercel
- **Backend changes** (e.g. API, FastAPI, business logic) → deploy to Fly.io
- **Infrastructure changes** (e.g. schema, env, config) → verify compatibility with Supabase, Redis, etc.

### Step 4 — Safe commit procedure

- Stage only relevant files: `git status`, then `git add <relevant files>`
- Commit using **Wraith commit style** (imperative subject, no feat:/fix: prefix)

### Step 5 — Push to remote

- Push the feature branch: `git push origin <branch-name>`
- If CI/CD is configured: PR may trigger preview; merge to main triggers production (see [reference.md](reference.md) for this repo’s CI).

### Step 6 — Deployment trigger

- **Vercel**: Automatic on push/merge or PR (when connected)
- **Fly.io**: Run deploy from backend directory as noted in [reference.md](reference.md) (e.g. `fly deploy --dockerfile Dockerfile.flyio`); ensure backend starts successfully

### Step 7 — Deployment verification

- Application URL loads; API endpoints respond; database connections work; logs show no runtime errors
- Check Vercel deployment dashboard, Fly.io logs, Supabase connection status as applicable

## Safety rules

The skill must never:

- Push directly to production without verification
- Overwrite environment variables
- Modify database schema without migration review
- Trigger deployment if tests fail (rely on CI; do not bypass it)

## 80/20 principle

Focus only on: detect infrastructure, commit safely, trigger deployment, verify application health. Avoid steps that do not impact deployment reliability.

## Output behavior

When the skill runs, produce:

1. **Deployment platform detected** (e.g. Hybrid: Vercel + Fly.io + Supabase)
2. **Components affected** (frontend, backend, infrastructure/config)
3. **Git actions performed** (branch created, files staged, commit message, push)
4. **Deployment triggered** (Vercel on merge/PR; Fly deploy command if run)
5. **Deployment verification result** (URLs checked, health/logs, or what to verify next)

See [examples.md](examples.md) for full example output blocks.
