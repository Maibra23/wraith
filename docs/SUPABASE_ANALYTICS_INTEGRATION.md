# Supabase Analytics & Behavioral Intelligence Integration (Wraith)

This document is the technical reference for how Supabase is integrated into Wraith to provide:

- Behavioral analytics (product usage and engagement)
- System diagnostics (pipeline timings, errors, reliability)
- Feedback loops for improving the reasoning pipeline (parsing, classification, solving, verification, explanations, visualization)

The design is intentionally NOT “marketing analytics”. It is a system intelligence layer.

---

## A) Conceptual Design

### Purpose of Supabase within Wraith

Supabase is the durable analytics + diagnostics data plane. It provides:

- PostgreSQL storage for raw events and structured pipeline logs
- Strong access control (RLS) and schema separation
- Edge Functions for event ingestion, validation, enrichment, and batching
- A query surface for dashboards, investigations, and offline analysis

### Role in analytics, diagnostics, and system intelligence

Wraith analytics is separated into:

1) Behavioral analytics (tier-1, non-sensitive)
- “What did the user do?” (navigation, interactions, refinements, exports)
- “How engaged were they?” (section dwell proxies, viz interaction depth)

2) System diagnostics (restricted, may be sensitive operationally)
- “What did the system do?” (stage durations, solver, verification outcomes)
- “Where did it fail?” (error_kind, error_code; detailed errors in restricted diagnostics tables)

### Relationship with the LLM pipeline

Supabase enables measurable improvements to:

- Parsing robustness (warnings/failures correlated with scenario features)
- Classification stability (confidence calibration; disambiguation triggers)
- Solver correctness and verification coverage (verification rates by game_type/solver)
- Explanation clarity (section engagement patterns; confusion proxies)
- Visualization effectiveness (interaction depth by viz type)

### Interaction with frontend and backend components

- Frontend emits behavioral events via an Edge Function (not direct DB writes).
- Backend emits pipeline diagnostics correlated to the same IDs, either via:
  - Edge Function ingestion, or
  - Direct DB write using the server role key (only from backend).

---

## B) Architecture

### High-level overview

```mermaid
flowchart TB
  subgraph Frontend
    UI[UIComponents]
    Tracker[AnalyticsTracker]
  end

  subgraph Backend
    API[FastAPI]
    Pipeline[AnalysisPipeline]
    Diag[DiagnosticsLogger]
  end

  subgraph Supabase
    Edge[EdgeFunctions]
    DB[(Postgres)]
  end

  UI --> Tracker
  Tracker -->|BatchEvents| Edge
  Edge -->|ValidateEnrichInsert| DB

  API --> Pipeline
  Pipeline --> Diag
  Diag -->|InsertDiagnostics| DB
```

### Data flow across components

1) Frontend initializes identity/session
- Generates a stable anonymous `user_id` (UUID v4) stored in browser storage.
- Generates a `client_session_id` (UUID v4) per visit/tab session; rotates on inactivity.

2) Frontend emits events
- Events include `user_id`, `client_session_id`, and optional `analysis_id`.
- Events are batched and sent to Edge ingestion.

3) Backend processes analysis
- `POST /analyze` creates a new backend analysis session id:
  - `analysis_id` = `AnalysisResult.session_id` (UUID v4 string).
- `POST /analyze/{analysis_id}/refine` reuses the same `analysis_id` and produces a new execution/iteration.
- Backend logs stage timings and outcomes correlated to:
  - `analysis_id` (session)
  - `execution_id` + `iteration` (execution)
  - the client correlation IDs (passed from frontend via headers or request body)

### Separation: behavioral analytics vs system diagnostics

- Behavioral analytics tables live in schema `analytics` and contain only tier-1 non-sensitive fields.
- Diagnostics tables live in schema `diagnostics` and may contain operationally sensitive details.

### Privacy-layer separation (two-tier model)

Tier-1 (default):
- Stores only non-sensitive events and derived features (no scenario text; no raw context dumps).

Tier-2 (restricted, optional):
- Stores redacted samples in schema `analytics_private`, for short retention and controlled access.

---

## C) Data & Pipelines

### Identity and correlation model (Wraith-tailored)

Wraith uses four distinct identifiers (do not collapse them):

1) `user_id` (stable anonymous user)
- Type: UUID v4
- Created client-side once; persists across visits

2) `client_session_id` (visit/session)
- Type: UUID v4
- Created client-side per visit/tab; rotates on inactivity timeout

3) `analysis_id` (analysis session)
- Type: UUID v4
- Created server-side in the backend pipeline (`AnalysisResult.session_id`)
- Created once on initial `POST /analyze`
- Reused by `POST /analyze/{analysis_id}/refine` (Wraith refinement does not create a new analysis_id)

4) `execution_id` + `iteration` (analysis execution)
- Type: `execution_id` is UUID v4; `iteration` is integer
- One per pipeline execution (initial analyze and each refine)
- Stored as rows in `analytics.analysis_executions` linked to the stable `analysis_id`

### Event tracking pipeline

Origin: Frontend
- Generates events with minimal, non-sensitive properties.
- Batches events and posts to Edge ingestion endpoint.

Transform: Edge Function
- Validates schema/version.
- Enforces tier-1 property allowlist (rejects suspicious keys like raw scenario text).
- Optionally enriches `country_code` (do not store IP).

Storage: Postgres (schema `analytics`)
- Inserts into `analytics.events` (tier-1).
- Updates `analytics.client_sessions` counters and `last_seen_at`.

Consumption:
- SQL queries/views/materialized views for dashboards.
- Offline analysis for product + model improvement.

### Session lifecycle tracking pipeline

Origin: Frontend tracker
- Emits `session_start`, `page_view`, and `session_end`.
- Updates `client_session_id` rotation on inactivity.

Edge ingestion ensures:
- `analytics.users` is upserted by `user_id`.
- `analytics.client_sessions` is upserted by `client_session_id`.

### Metrics aggregation pipeline

Principle:
- Keep tier-1 raw event logs for 90 days.
- Keep tier-1 `analysis_sessions` + `analysis_executions` for longer (e.g., 1 year).
- Precompute only what is necessary for latency/cost (views first; materialized views later).

### Derived/custom metrics pipeline

Derived metrics are computed from stable raw signals, e.g.:

- Engagement depth: counts of explanation expands, viz interactions, refinements
- Confusion proxy: high refinement count + low explanation dwell events
- Drop-off: funnel conversion across event names

Version derived logic when definitions change (schema_version + metric_version patterns).

### Diagnostics and performance monitoring pipeline

Origin: Backend pipeline
- Emits stage durations and outcomes (parse/classify/solve/verify/explain).
- Emits normalized error_kind/error_code into tier-1 `analytics.analysis_executions`.
- Emits detailed error data into `diagnostics.error_events` (restricted).

Consumption:
- Reliability dashboards (verification rate, warning rate, latency percentiles)
- Incident debugging (diagnostics.error_events)

### LLM improvement feedback loops

Examples:

- Parsing: high warning_types for certain scenario_length buckets → prompt/parser improvements
- Classification: low confidence and high disambiguation rate by game_type → adjust rules or prompts
- Verification: low verification_was_checked coverage → extend verifiers or ensure they run where intended
- Explanation: low deep_read_rate in key sections → revise explanation prompt structure

---

## D) Workflow & System Behavior

### How tracking works (runtime behavior)

Frontend:
- On app load: ensure `user_id`.
- On first interaction: ensure `client_session_id`.
- Queue events in memory and persist to localStorage if offline.
- Flush events on interval and on visibility/pagehide events.

Backend:
- Accept correlation IDs from frontend (headers or body).
- Generate `analysis_id` server-side.
- Upsert `analytics.analysis_sessions` once per `analysis_id` and increment `current_iteration`.
- Insert one row into `analytics.analysis_executions` per pipeline execution (analyze and each refine).
- Emit optional stage-level events only if needed for debugging (prefer structured execution fields over many events).

### When events are triggered

Minimum must-have events:
- `session_start`, `page_view`, `analysis_submitted`, `analysis_completed`/`analysis_failed`
- `refinement_triggered`, `refinement_completed`
- `visualization_interacted`, `explanation_section_expanded`/`collapsed`
- `export_initiated`, `export_completed`

### How sessions are defined and updated

- `client_session_id` represents a user’s visit context.
- Rotate if inactive for N minutes (configurable).
- Update `last_seen_at` on every batch ingest.
- Derive duration at `session_end` or at ingestion when `ended_at` is known.

### How analytics influence system behavior

Default: analytics is observational only (does not affect user output).

Optional future behavior:
- Experiment assignment (A/B prompts) based on stable `user_id`.
- Feature flags guided by observed stability metrics (with strict controls).

---

## E) API & Endpoints

### Event ingestion strategy

Primary endpoint (Edge Function):
- `POST /functions/v1/ingest-events`

Request (conceptual):
- Contains `schema_version`, `user_id`, `client_session_id`, `events[]`
- Each event contains: `name`, `category`, `event_time`, `page_path`, `component`, `properties`, optional `analysis_id`

Validation rules:
- Reject events missing correlation IDs.
- Enforce a tier-1 property allowlist (no raw scenario text, no full context dumps).
- Enforce max payload size and per-event property size limits.

Error handling:
- Return structured error codes (validation_error, rate_limited, server_error).
- Frontend retries with exponential backoff.

Rate limiting considerations:
- Apply per `client_session_id` and/or IP at the edge.
- Keep ingestion cheap: batch inserts and minimal synchronous work.

Diagnostics ingestion (two options):
1) Backend writes directly to Postgres using server role key (recommended for simplicity).
2) Backend calls a separate Edge Function `ingest-diagnostics` to centralize validation.

---

## F) Security & Privacy

### Two-tier privacy design

Tier-1 (default):
- Non-sensitive operational + behavioral signals only
- Stored in `analytics` schema tables

Tier-2 (restricted, optional):
- Redacted scenario/context samples for QA
- Stored in `analytics_private.scenario_samples`
- Strict retention (7–30 days) and strict access controls

### Anonymization/pseudonymization strategy

- `user_id` and `client_session_id` are pseudonymous UUIDs.
- Scenario fingerprint is HMAC-SHA256 server-side (never plain hash).
- Avoid storing IP; store only `country_code` if needed.

### Access control and permissions

- Enable RLS on `analytics.*` tables.
- Disallow direct client writes; only allow inserts via Edge Function service role.
- Restrict `diagnostics.*` and `analytics_private.*` to backend/service role and admin users only.

### Sensitive data handling

Anti-patterns (do not do):
- Storing raw scenario text in tier-1 events.
- Storing full `GameContext` in tier-1.
- Logging stack traces or raw exception strings in tier-1 analytics.

---

## G) Database Evolution & Migrations

### Migration strategy

- Use migrations for ALL DDL (tables, indexes, RLS policies).
- Prefer additive changes and expand/contract patterns.

### Expand-contract patterns

Safe approach:
1) Expand: add new columns/tables, write both old and new
2) Backfill: migrate data in batches
3) Switch reads: move queries/dashboards to new schema
4) Contract: drop old columns/tables after verification

### Large-scale data migration handling

- Backfill in batches with idempotent migrations or admin scripts.
- Avoid long-running locks (add indexes concurrently where supported).
- Always plan rollback for schema changes that affect ingestion.

### Anti-pattern avoidance

- Don’t rename core identifiers without compatibility views.
- Don’t change primary key types in-place.
- Don’t embed PII handling into tier-1 schemas.

---

## H) Operational & Performance Considerations

### Storage efficiency

- Batch client events and sample high-volume interactions.
- Keep tier-1 properties minimal and versioned.
- Keep tier-2 strictly optional and short retention.

### Query performance

Base indices:
- `analytics.events (client_session_id, event_time)`
- `analytics.events (analysis_id, event_time)`
- `analytics.analysis_executions (created_at)`
- `analytics.analysis_executions (game_type)`
- `analytics.analysis_executions (analysis_id, iteration)`
- GIN on `analytics.events.properties` only if JSONB querying is required (monitor bloat).

### Aggregation vs raw logging

- Start with views for common KPIs.
- Add materialized views only when latency/cost demands.
- Refresh strategy depends on available scheduling (do not assume pg_cron).

### Scaling implications

- If event volume grows, consider partitioning `analytics.events` by month (planned via expand/contract).
- Keep ingestion logic simple; avoid complex per-event synchronous enrichment.

### Monitoring and debugging

- Monitor ingestion failures and rate limiting at Edge Functions.
- Use `diagnostics.error_events` for detailed pipeline errors and correlation by `request_id` and `analysis_id`.

