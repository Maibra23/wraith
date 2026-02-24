---
name: wraith-commit-style
description: Generates commit messages that match the Wraith project's style: imperative subject summarizing scope, optional bullet body, and clarity/UX-focused closing. Use when writing or amending commit messages, squashing commits, or when the user asks for commit message help in this repository.
---

# Wraith Commit Message Style

## When to Use

Apply this style when:
- Writing or suggesting commit messages in the Wraith repo
- Amending or squashing commits
- Reviewing PRs and suggesting commit message wording

## Subject Line

- Use imperative mood: Add, Update, Refactor, Enhance, Implement, Remove, Modify, Revise, Introduce, Improve.
- One sentence that summarizes the full scope of the commit. Multiple areas (backend + frontend + docs) can be combined in one subject.
- Optional closing phrase: "These changes aim to [enhance | improve | ensure] [clarity | functionality | user experience] across the application."
- No conventional commit prefix (no feat:, fix:) in this repo.

## Body (Optional)

- Use when the commit touches many files or distinct areas.
- Use a bullet list with hyphen. One bullet per logical change or area.
- Prefer concrete references: component names, file/module names, or user-visible behavior.
- Optional closing line: "All changes aim to enhance clarity and usability across the application."

## Scope Vocabulary

Use these terms consistently when they apply:

| Area | Terms |
|------|--------|
| Backend | backend, API, analyze route, solvers, LLM, middleware, error handling, logging |
| Frontend | frontend, components, layout, UX, visualization, accessibility, tooltip, styling |
| Config / Ops | Makefile, .env, docker-compose, settings, CORS, types |
| Docs | documentation, README, API docs, quick start |

## Examples

**Single-area, no body:**
```
Update CORS middleware in backend to allow OPTIONS method and adjust TypeScript types import path in frontend for development environment. These changes enhance API functionality and ensure correct type references in the application.
```

**Multi-area with body:**
```
Enhance visualization components by implementing whole-word boundary checks for action matching in payoff matrices and game trees, improving accuracy in outcome detection. Introduce zoom and pan functionality in the game tree visualization for better user interaction. Update tooltip content across various charts to provide clearer data representation. These changes aim to improve user experience and data clarity in visualizations.
```

**Refactor-focused:**
```
Refactor visualization components to utilize formatDisplayNumber for consistent number formatting across various charts and matrices. Update assumption-sliders, bid-strategy-chart, game-tree, pareto-frontier, payoff-matrix, shapley-breakdown, and strategy-simplex components to enhance readability and maintain uniformity in numerical displays. These changes aim to enhance user experience and ensure clarity in data presentation.
```

**Body with bullets (larger change):**
```
Implement Approach B: Holistic Transformation for results page
Complete UX redesign with advanced features:

- Sticky header with game type, confidence, and section dots
- Dismissible warnings banner at top
- Enhanced animations and section navigation
- Smart explanation defaults and What-If improvements

All features tested and build verified.
```

## Anti-Patterns

- Do not use conventional commit prefixes (feat:, fix:, docs:) unless the project adopts them later.
- Do not write subject lines that only name a single file (e.g. "Update analyze.py"); summarize the behavioral or user-facing change.
- Do not mix present tense in subject ("Updates X") or past ("Updated X"); use imperative ("Update X").

## Additional Examples

For more real commit samples from this repo, see [examples.md](examples.md).
