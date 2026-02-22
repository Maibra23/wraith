---
name: Supabase Analytics Integration
overview: Design a comprehensive Supabase-based analytics and behavioral intelligence system for the game theory analysis platform, covering schema design, event tracking, data governance, and LLM pipeline improvement strategies.
todos:
  - id: supabase-setup
    content: Configure Supabase project, keys, and environment variables (frontend publishable key, backend service role key, edge function env)
    status: pending
  - id: schema-creation
    content: Create analytics/diagnostics schemas, tables, indexes, and RLS policies via migrations
    status: pending
  - id: edge-ingest
    content: Implement Supabase Edge Function(s) for event ingestion, validation, enrichment (country), and batching
    status: pending
  - id: frontend-tracker
    content: Create frontend analytics tracker module (stable user_id + client_session_id, batching, sampling, offline queue)
    status: pending
  - id: backend-logger
    content: Implement backend diagnostics logger (pipeline stage timings and outcomes) correlated to client_session_id and analysis_id
    status: pending
  - id: instrumentation
    content: Instrument frontend and backend at agreed points (analyze/refine pipeline, what-if explorer, explanation and visualization interactions)
    status: pending
  - id: aggregation
    content: Implement aggregation strategy (views/materialized views where appropriate) and dashboards/queries
    status: pending
  - id: retention-privacy
    content: Implement retention policies and the two-tier privacy model (tier-1 non-sensitive, tier-2 restricted sensitive samples)
    status: pending
  - id: verification
    content: Validate correctness of metrics definitions (users/sessions/analyses/conversions) against Wraith flows and edge cases
    status: pending
isProject: false
---

# Supabase Analytics Integration - Feasibility and Design

## Executive Summary

Integrating Supabase as an analytics + diagnostics data plane for Wraith is **highly feasible and strategically valuable** because Wraith already has a stage-oriented pipeline (`parse → classify → solve → verify → explain`) and a bounded UI flow (submit → results → visualize/explain → what-if refine → export). The plan is explicitly tailored to Wraith by (1) using a corrected identity/session model (client `user_id` + `client_session_id` + backend `analysis_id`) and (2) enforcing a two-tier privacy design so sensitive scenario content never enters tier-1 analytics tables.

---

## 1. Strategic Assessment

### Value Proposition

**High Value:**

- **Model Improvement**: Direct feedback loop for LLM parsing, classification, and explanation quality
- **System Intelligence**: Understand which game types users struggle with, where drop-offs occur
- **Performance Monitoring**: Track solver performance, LLM latency, verification success rates
- **Product Analytics**: Session patterns, feature adoption, engagement depth

**Current Gap:**

- No persistence layer (in-memory sessions expire after 60 minutes)
- No visibility into user behavior patterns
- No ability to correlate pipeline failures with input characteristics
- No A/B testing capability for prompt improvements

### Complexity vs. Benefit Analysis


| Aspect                  | Complexity | Benefit | Net Value  |
| ----------------------- | ---------- | ------- | ---------- |
| Schema setup            | Low        | High    | Positive   |
| Event instrumentation   | Medium     | High    | Positive   |
| Query/aggregation logic | Medium     | High    | Positive   |
| Privacy compliance      | Medium     | Medium  | Neutral    |
| Maintenance overhead    | Low        | N/A     | Acceptable |


**Recommendation**: Proceed with implementation. The system's analytical capabilities will significantly improve with structured behavioral data.

---

## 2. Supabase Schema Design

### Core Tables

```sql
-- ---------------------------------------------------------------------------
-- Corrected identity/session model (Wraith-tailored)
--
-- user_id (stable): anonymous user identity stored in browser (uuid v4).
-- client_session_id (visit): browser tab/session identity (uuid v4), rotates by inactivity.
-- analysis_id (run): backend AnalysisResult.session_id (uuid v4 string), one per /analyze and /refine output.
-- ---------------------------------------------------------------------------

-- Optional: create schemas to enforce separation-of-concerns at the database level
-- (RLS still applies per-table; schemas primarily improve organization and least-privilege grants).
CREATE SCHEMA IF NOT EXISTS analytics;
CREATE SCHEMA IF NOT EXISTS diagnostics;
CREATE SCHEMA IF NOT EXISTS analytics_private;

-- Tier-1: analytics identity (non-sensitive)
CREATE TABLE analytics.users (
  user_id UUID PRIMARY KEY,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  first_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  consent_state TEXT NOT NULL DEFAULT 'unknown'
);

-- Tier-1: client session lifecycle (non-sensitive)
CREATE TABLE analytics.client_sessions (
  client_session_id UUID PRIMARY KEY,
  user_id UUID NOT NULL REFERENCES analytics.users(user_id),
  started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  ended_at TIMESTAMPTZ,
  duration_ms INTEGER,
  entry_path TEXT,
  exit_path TEXT,
  referrer TEXT,
  device_family TEXT,
  os_family TEXT,
  browser_family TEXT,
  country_code TEXT,
  page_views INTEGER NOT NULL DEFAULT 0,
  events_count INTEGER NOT NULL DEFAULT 0,
  analyses_count INTEGER NOT NULL DEFAULT 0,
  converted BOOLEAN NOT NULL DEFAULT FALSE,
  conversion_types TEXT[] NOT NULL DEFAULT '{}'
);

-- Tier-1: analysis session (Wraith backend session_id)
--
-- Important Wraith-specific behavior:
-- - POST /analyze creates analysis_id (AnalysisResult.session_id)
-- - POST /analyze/{analysis_id}/refine reuses the SAME analysis_id
-- Therefore: store the container (analysis_sessions) separately from each execution/iteration.
CREATE TABLE analytics.analysis_sessions (
  analysis_id UUID PRIMARY KEY,
  client_session_id UUID NOT NULL REFERENCES analytics.client_sessions(client_session_id),
  user_id UUID NOT NULL REFERENCES analytics.users(user_id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  last_updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  current_iteration INTEGER NOT NULL DEFAULT 0
);

-- Tier-1: analysis execution (one row per pipeline run: initial analyze or each refine)
CREATE TABLE analytics.analysis_executions (
  execution_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  analysis_id UUID NOT NULL REFERENCES analytics.analysis_sessions(analysis_id) ON DELETE CASCADE,
  iteration INTEGER NOT NULL,
  execution_kind TEXT NOT NULL, -- analyze | refine

  -- Denormalized for cheaper analytics queries
  client_session_id UUID NOT NULL REFERENCES analytics.client_sessions(client_session_id),
  user_id UUID NOT NULL REFERENCES analytics.users(user_id),

  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

  -- Correlation/observability
  request_id TEXT,
  api_route TEXT, -- e.g. /analyze or /analyze/{id}/refine

  -- Scenario fingerprinting (tier-1 only)
  -- Use HMAC-SHA256 with a server secret (NOT plain SHA-256) to reduce re-identification risk.
  scenario_hmac TEXT,
  scenario_length INTEGER,

  -- For refine runs (non-sensitive)
  parameter_updates JSONB NOT NULL DEFAULT '{}'::jsonb,

  -- Pipeline timings (ms)
  parse_duration_ms INTEGER,
  disambiguate_duration_ms INTEGER,
  classify_duration_ms INTEGER,
  solve_duration_ms INTEGER,
  verify_duration_ms INTEGER,
  explain_duration_ms INTEGER,
  total_duration_ms INTEGER,

  -- Parse/classify outputs (non-sensitive)
  num_players INTEGER,
  num_payoffs INTEGER,
  game_type TEXT,
  classification_confidence REAL,
  used_llm_disambiguation BOOLEAN NOT NULL DEFAULT FALSE,

  -- Solver/verification
  solver_name TEXT,
  verification_status TEXT,
  verification_scope TEXT,
  verification_was_checked BOOLEAN NOT NULL DEFAULT FALSE,
  verification_is_valid BOOLEAN,

  -- Model + quality signals
  model_used TEXT,
  warning_count INTEGER NOT NULL DEFAULT 0,
  warning_types TEXT[] NOT NULL DEFAULT '{}',
  had_warnings BOOLEAN NOT NULL DEFAULT FALSE,

  success BOOLEAN NOT NULL DEFAULT TRUE,
  error_kind TEXT, -- normalized: validation_error, llm_error, solver_error, internal_error
  error_code TEXT, -- stable internal code; avoid raw exception messages in tier-1

  UNIQUE (analysis_id, iteration)
);

-- Tier-1: generic event log (behavioral analytics, non-sensitive)
CREATE TABLE analytics.events (
  event_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES analytics.users(user_id),
  client_session_id UUID NOT NULL REFERENCES analytics.client_sessions(client_session_id),
  analysis_id UUID REFERENCES analytics.analysis_sessions(analysis_id),

  event_time TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  origin TEXT NOT NULL,   -- frontend | backend | edge
  category TEXT NOT NULL, -- navigation | input | results | what_if | export | error | pipeline
  name TEXT NOT NULL,     -- e.g. analysis_submitted, visualization_tab_changed
  page_path TEXT,
  component TEXT,

  -- Versioning for future-proofing
  schema_version INTEGER NOT NULL DEFAULT 1,

  -- Event properties MUST be non-sensitive in tier-1.
  properties JSONB NOT NULL DEFAULT '{}'::jsonb
);

-- Tier-1: refinement events that need first-class queryability (non-sensitive)
CREATE TABLE analytics.refinements (
  refinement_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  analysis_id UUID NOT NULL REFERENCES analytics.analysis_sessions(analysis_id),
  execution_id UUID REFERENCES analytics.analysis_executions(execution_id),
  user_id UUID NOT NULL REFERENCES analytics.users(user_id),
  client_session_id UUID NOT NULL REFERENCES analytics.client_sessions(client_session_id),
  refinement_number INTEGER NOT NULL,
  parameters_changed JSONB NOT NULL DEFAULT '{}'::jsonb,
  duration_ms INTEGER,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Diagnostics: backend error detail (restricted; may contain stack traces / raw messages)
-- Only backend/service-role should write; no client writes.
CREATE TABLE diagnostics.error_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID,
  client_session_id UUID,
  analysis_id UUID,
  request_id TEXT,
  pipeline_stage TEXT,
  error_kind TEXT,
  error_message TEXT,
  context JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Tier-2 privacy: restricted sensitive samples (optional, short retention)
-- This is where (redacted) scenario snippets or structured context samples can live.
CREATE TABLE analytics_private.scenario_samples (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  analysis_id UUID REFERENCES analytics.analysis_sessions(analysis_id),
  execution_id UUID REFERENCES analytics.analysis_executions(execution_id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  redaction_version INTEGER NOT NULL DEFAULT 1,
  scenario_redacted TEXT,         -- optional; never raw by default
  game_context_redacted JSONB,    -- optional; never full by default
  labels JSONB NOT NULL DEFAULT '{}'::jsonb -- e.g. manual QA tags, known failure mode labels
);

-- Indexing essentials (illustrative; implement in migrations)
CREATE INDEX IF NOT EXISTS idx_events_session_time ON analytics.events (client_session_id, event_time DESC);
CREATE INDEX IF NOT EXISTS idx_events_analysis_time ON analytics.events (analysis_id, event_time DESC);
CREATE INDEX IF NOT EXISTS idx_exec_created_at ON analytics.analysis_executions (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_exec_game_type ON analytics.analysis_executions (game_type);
CREATE INDEX IF NOT EXISTS idx_exec_analysis_iter ON analytics.analysis_executions (analysis_id, iteration DESC);
CREATE INDEX IF NOT EXISTS idx_events_props_gin ON analytics.events USING GIN (properties);
```

### Aggregation Tables (Materialized Views)

```sql
-- Daily aggregates
CREATE MATERIALIZED VIEW daily_metrics AS
SELECT
  DATE_TRUNC('day', created_at) AS date,
  COUNT(DISTINCT user_id) AS unique_users,
  COUNT(DISTINCT client_session_id) AS client_sessions,
  COUNT(DISTINCT analysis_id) AS analyses,
  COUNT(*) AS executions,
  AVG(total_duration_ms) AS avg_duration_ms,
  COUNT(*) FILTER (WHERE verification_status = 'verified') AS verified_count,
  COUNT(*) FILTER (WHERE had_warnings) AS warning_count,
  ARRAY_AGG(DISTINCT game_type) AS game_types_seen
FROM analytics.analysis_executions
GROUP BY DATE_TRUNC('day', created_at);

-- Game type metrics
CREATE MATERIALIZED VIEW game_type_metrics AS
SELECT
  game_type,
  COUNT(*) AS executions,
  AVG(classification_confidence) AS avg_confidence,
  AVG(total_duration_ms) AS avg_duration_ms,
  COUNT(*) FILTER (WHERE verification_status = 'verified') / COUNT(*)::FLOAT AS verification_rate,
  COUNT(*) FILTER (WHERE used_llm_disambiguation) / COUNT(*)::FLOAT AS disambiguation_rate
FROM analytics.analysis_executions
GROUP BY game_type;
```

---

## 3. Event Tracking Framework

### Event Taxonomy

All events MUST include the correlation identifiers:

- `user_id` (stable anonymous UUID)
- `client_session_id` (visit UUID)
- `analysis_id` (backend run UUID; nullable for non-analysis events)

**Category: User Flow**


| Event Name      | Properties                | Purpose             |
| --------------- | ------------------------- | ------------------- |
| `page_view`     | path, referrer            | Navigation tracking |
| `session_start` | entry_path, device_family | Session initiation  |
| `session_end`   | duration_ms, events_count | Session completion  |


**Category: Input**


| Event Name              | Properties                  | Purpose             |
| ----------------------- | --------------------------- | ------------------- |
| `scenario_input_start`  | -                           | User begins typing  |
| `scenario_input_change` | character_count, elapsed_ms | Typing progress     |
| `example_selected`      | example_id, example_type    | Template usage      |
| `analysis_submitted`    | scenario_length, word_count | Submission tracking |


**Category: Pipeline**


| Event Name           | Properties                                              | Purpose                  |
| -------------------- | ------------------------------------------------------- | ------------------------ |
| `parse_completed`    | duration_ms, player_count, payoff_count                 | Parse metrics            |
| `classify_completed` | duration_ms, game_type, confidence, used_disambiguation | Classification metrics   |
| `solve_completed`    | duration_ms, solver_type, equilibrium_type              | Solver metrics           |
| `verify_completed`   | duration_ms, status, scope                              | Verification metrics     |
| `explain_completed`  | duration_ms, assumption_count, param_count              | Explanation metrics      |
| `analysis_completed` | total_duration_ms, analysis_id                          | Full pipeline completion |
| `analysis_failed`    | stage, error_kind, error_code                           | Pipeline failure         |


**Category: Results Interaction**


| Event Name                      | Properties                       | Purpose                |
| ------------------------------- | -------------------------------- | ---------------------- |
| `recommendation_viewed`         | analysis_id, dwell_time_ms       | Main result engagement |
| `visualization_tab_changed`     | from_type, to_type               | Viz navigation         |
| `visualization_interacted`      | viz_type, interaction_type, data | Deep engagement        |
| `explanation_section_expanded`  | section_name                     | Content exploration    |
| `explanation_section_collapsed` | section_name, dwell_time_ms      | Reading patterns       |
| `tooltip_viewed`                | tooltip_id, context              | Help seeking           |


**Category: What-If Explorer**


| Event Name             | Properties                        | Purpose               |
| ---------------------- | --------------------------------- | --------------------- |
| `slider_adjusted`      | param_name, old_value, new_value  | Parameter exploration |
| `preset_selected`      | preset_name                       | Quick scenario usage  |
| `refinement_triggered` | params_changed, refinement_number | Re-analysis           |
| `refinement_completed` | duration_ms, changes_detected     | Re-analysis result    |
| `history_restored`     | history_index                     | Backtracking          |


**Category: Export**


| Event Name          | Properties        | Purpose          |
| ------------------- | ----------------- | ---------------- |
| `export_initiated`  | format            | Export intent    |
| `export_completed`  | format, file_size | Export success   |
| `share_link_copied` | -                 | Sharing behavior |


**Category: Errors**


| Event Name         | Properties            | Purpose             |
| ------------------ | --------------------- | ------------------- |
| `validation_error` | field, constraint     | Input errors        |
| `rate_limit_hit`   | endpoint              | Capacity issues     |
| `network_error`    | endpoint, status_code | Connectivity issues |


### Event Granularity Guidelines

**Log Everything (Raw):**

- Pipeline stage completions with full timing
- Error events with context
- Key user actions (submissions, exports, refinements)

**Sample (10-25%):**

- Mouse movements and scroll events
- Intermediate typing events
- Hover interactions

**Aggregate Only:**

- Session summaries (not individual page views)
- Daily/weekly rollups for dashboards

---

## 4. Custom Metrics for Game Theory Platform

### Classification Quality Metrics

```typescript
interface ClassificationMetrics {
  // Proxy for accuracy (based on user behavior after classification)
  classificationAccuracyProxy: number; // % of analyses with no refinements
  disambiguationRate: number; // % requiring LLM fallback
  confidenceDistribution: { bucket: string; count: number }[];
  gameTypeDistribution: { type: string; count: number; avgConfidence: number }[];
}
```

**Calculation:**

- High re-analysis rate for a game type suggests classification issues
- Correlation between confidence and refinement rate validates confidence calibration

### Engagement Depth Metrics

```typescript
interface EngagementMetrics {
  explanationExpansionRate: number; // % who expand explanation sections
  visualizationInteractionDepth: number; // Avg interactions per viz
  whatIfExplorationRate: number; // % who use sliders
  avgSlidersAdjusted: number; // Avg distinct params adjusted
  refinementRate: number; // % who trigger re-analysis
  exportRate: number; // % who export results
}
```

### Pipeline Health Metrics

```typescript
interface PipelineHealthMetrics {
  p50LatencyMs: number;
  p95LatencyMs: number;
  p99LatencyMs: number;
  errorRate: number;
  verificationPassRate: number;
  warningRate: number;
  stageBreakdown: {
    stage: string;
    avgDurationMs: number;
    p95DurationMs: number;
    errorRate: number;
  }[];
}
```

### Predictive/Derived Metrics

**Probability of Scenario Completion:**

```sql
-- Model based on historical completion rates by scenario characteristics
SELECT
  CASE
    WHEN scenario_length < 100 THEN 'short'
    WHEN scenario_length < 500 THEN 'medium'
    ELSE 'long'
  END AS length_bucket,
  COUNT(*) FILTER (WHERE verification_status = 'verified') / COUNT(*)::FLOAT AS completion_rate
FROM analytics.analysis_executions
WHERE execution_kind = 'analyze'
GROUP BY length_bucket;
```

**Likelihood of User Confusion:**

```sql
-- High indicator: multiple refinements + low explanation engagement.
-- Note: This uses tier-1 events (no content), and treats explanation dwell time
-- as an event property recorded by the frontend tracker.
SELECT
  analysis_id,
  CASE
    WHEN refinement_count > 3 THEN 'high'
    WHEN avg_explanation_dwell_ms < 5000 AND explanation_expansions < 2 THEN 'medium'
    ELSE 'low'
  END AS confusion_likelihood
FROM (
  SELECT
    s.analysis_id,
    COUNT(r.refinement_id) AS refinement_count,
    AVG((e.properties->>'dwell_time_ms')::int) AS avg_explanation_dwell_ms,
    COUNT(*) FILTER (WHERE e.name = 'explanation_section_expanded') AS explanation_expansions
  FROM analytics.analysis_sessions s
  LEFT JOIN analytics.refinements r ON r.analysis_id = s.analysis_id
  LEFT JOIN analytics.events e ON e.analysis_id = s.analysis_id
    AND e.name IN ('explanation_section_expanded', 'explanation_section_collapsed')
    AND (e.properties ? 'dwell_time_ms')
  GROUP BY s.analysis_id
) sub;
```

**Drop-off Risk During Analysis Steps:**

```sql
-- Track funnel: input -> submitted -> completed -> explored -> exported
WITH funnel AS (
  SELECT
    COUNT(DISTINCT client_session_id) AS client_sessions,
    COUNT(DISTINCT client_session_id) FILTER (WHERE name = 'analysis_submitted') AS submitted,
    COUNT(DISTINCT client_session_id) FILTER (WHERE name = 'analysis_completed') AS completed,
    COUNT(DISTINCT client_session_id) FILTER (WHERE name = 'visualization_interacted') AS explored,
    COUNT(DISTINCT client_session_id) FILTER (WHERE name = 'export_completed') AS exported
  FROM analytics.events
  WHERE event_time > NOW() - INTERVAL '7 days'
)
SELECT
  submitted::FLOAT / NULLIF(client_sessions, 0) AS submit_rate,
  completed::FLOAT / NULLIF(submitted, 0) AS completion_rate,
  explored::FLOAT / NULLIF(completed, 0) AS exploration_rate,
  exported::FLOAT / NULLIF(explored, 0) AS export_rate
FROM funnel;
```

---

## 5. Data Management and Governance Strategy

### Storage Efficiency

**Partitioning:**

```sql
-- Optional (only if volume warrants):
-- Partition analytics.events by month on event_time.
--
-- Note: partitioning is a schema decision; introduce it early or use an
-- expand/contract migration if you need to adopt it later.
--
-- Example sketch:
-- CREATE TABLE analytics.events (...) PARTITION BY RANGE (event_time);
-- CREATE TABLE analytics.events_2026_02 PARTITION OF analytics.events
--   FOR VALUES FROM ('2026-02-01') TO ('2026-03-01');
```

**Indexing Strategy:**

```sql
-- High-cardinality lookups
CREATE INDEX IF NOT EXISTS idx_events_session_time ON analytics.events(client_session_id, event_time DESC);
CREATE INDEX IF NOT EXISTS idx_events_user_time ON analytics.events(user_id, event_time DESC);
CREATE INDEX IF NOT EXISTS idx_events_name_time ON analytics.events(name, event_time DESC);
CREATE INDEX IF NOT EXISTS idx_exec_game_type ON analytics.analysis_executions(game_type);
CREATE INDEX IF NOT EXISTS idx_exec_created ON analytics.analysis_executions(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_exec_analysis_iter ON analytics.analysis_executions(analysis_id, iteration DESC);

-- JSONB queries
CREATE INDEX IF NOT EXISTS idx_events_properties ON analytics.events USING GIN(properties);
```

**Estimated Storage:**

- ~500 bytes per event (avg)
- 1000 users x 10 sessions x 50 events = 500K events/month = ~250MB/month raw
- With aggregation and compression: ~50MB/month effective

### Query Performance

**Real-time Dashboard Queries:**

- Use materialized views refreshed every 5-15 minutes
- Pre-aggregate common metrics (daily, weekly, by game type)

**Ad-hoc Analysis:**

- Direct queries against partitioned tables
- Prefer explicit SQL + views for reproducibility; add materialized views only when needed for latency/cost.

### Retention Policies


| Data Type                              | Retention               | Rationale                                               |
| -------------------------------------- | ----------------------- | ------------------------------------------------------- |
| Tier-1 behavioral events (`analytics`) | 90 days (configurable)  | Behavior patterns + funnels without long-lived tracking |
| Tier-1 analysis sessions/executions    | 1 year (configurable)   | Longitudinal model/pipeline improvement                 |
| Aggregated metrics/views               | Indefinite              | Trend analysis                                          |
| Diagnostics errors (`diagnostics`)     | 180 days (configurable) | Debugging and reliability tracking                      |
| Tier-2 sensitive samples (`private`)   | 7–30 days (strict)      | Short-lived QA/improvement only; minimize exposure      |
| Users/sessions identifiers             | Until deletion request  | Compliance and user rights                              |


```sql
-- Automated cleanup
CREATE OR REPLACE FUNCTION cleanup_old_events() RETURNS void AS $$
BEGIN
  DELETE FROM analytics.events WHERE event_time < NOW() - INTERVAL '90 days';
  DELETE FROM analytics.analysis_executions WHERE created_at < NOW() - INTERVAL '1 year';
  DELETE FROM analytics.analysis_sessions WHERE created_at < NOW() - INTERVAL '1 year';
  DELETE FROM diagnostics.error_events WHERE created_at < NOW() - INTERVAL '180 days';
  DELETE FROM analytics_private.scenario_samples WHERE created_at < NOW() - INTERVAL '30 days';
END;
$$ LANGUAGE plpgsql;

-- Scheduling note:
-- Do not assume pg_cron is enabled. Use ONE of:
-- (a) Supabase scheduled functions/cron if available in your project,
-- (b) an external job runner (GitHub Actions/CI) calling an RPC endpoint,
-- (c) periodic cleanup inside an internal admin process.
```

### Privacy and Compliance

#### Two-tier privacy model (Wraith requirement)

Tier-1 (default, non-sensitive):

- Store only: IDs, timestamps, coarse device dimensions, performance metrics, game_type/confidence, stage timings, warning/error codes, and non-sensitive interaction counts.
- Store scenario only as `scenario_hmac` + derived features (length, counts). No raw text.

Tier-2 (restricted, optional, short retention):

- Store only if explicitly enabled for QA/model improvement: redacted scenario snippets or redacted structured context.
- Keep in `analytics_private` with strict RLS/permissions and strict retention.

**Pseudonymization and anonymization:**

- Generate `user_id` and `client_session_id` client-side (UUID v4).
- Fingerprint scenario with HMAC-SHA256 server-side (NOT plain SHA-256).
- Never store raw IP addresses. If country is needed, enrich server-side during ingestion and persist only `country_code`.

**Data Minimization:**

- Do not store raw scenario text in tier-1. Prefer derived features and normalized metrics.
- Never store full `GameContext` in tier-1; store only non-sensitive aggregates (num_players, num_payoffs, timing buckets).
- Keep high-volume “noise” interactions sampled; store aggregates where possible.

**User Rights (GDPR-ready):**

```sql
-- Data export function
CREATE OR REPLACE FUNCTION export_user_data(p_user_id UUID)
RETURNS JSONB AS $$
DECLARE
  result JSONB;
BEGIN
  SELECT jsonb_build_object(
    'user', (SELECT row_to_json(u) FROM analytics.users u WHERE u.user_id = p_user_id),
    'client_sessions', (SELECT COALESCE(jsonb_agg(row_to_json(s)), '[]'::jsonb) FROM analytics.client_sessions s WHERE s.user_id = p_user_id),
    'analysis_sessions', (SELECT COALESCE(jsonb_agg(row_to_json(a)), '[]'::jsonb) FROM analytics.analysis_sessions a WHERE a.user_id = p_user_id),
    'analysis_executions', (SELECT COALESCE(jsonb_agg(row_to_json(x)), '[]'::jsonb) FROM analytics.analysis_executions x WHERE x.user_id = p_user_id),
    'events', (SELECT COALESCE(jsonb_agg(row_to_json(e)), '[]'::jsonb) FROM analytics.events e WHERE e.user_id = p_user_id)
  ) INTO result;
  RETURN result;
END;
$$ LANGUAGE plpgsql;

-- Data deletion function
CREATE OR REPLACE FUNCTION delete_user_data(p_user_id UUID) RETURNS void AS $$
BEGIN
  DELETE FROM analytics.events WHERE user_id = p_user_id;
  DELETE FROM analytics.refinements WHERE user_id = p_user_id;
  DELETE FROM analytics.analysis_executions WHERE user_id = p_user_id;
  DELETE FROM analytics.analysis_sessions WHERE user_id = p_user_id;
  DELETE FROM analytics.client_sessions WHERE user_id = p_user_id;
  DELETE FROM analytics.users WHERE user_id = p_user_id;
END;
$$ LANGUAGE plpgsql;
```

---

## 6. LLM Pipeline Improvement Strategy

### How Analytics Data Improves Each Stage

#### Parsing Robustness

**Data to Collect:**

- Scenario characteristics (length, word count, complexity indicators)
- Parse success/failure correlation with input patterns
- Warning types and frequencies
- Payoff extraction accuracy (via refinement rate as proxy)

**Improvement Loop:**

```
1. Identify scenarios with high warning rates
2. Cluster by characteristics (length, keywords, structure)
3. Generate targeted test cases
4. A/B test prompt improvements
5. Measure warning rate reduction
```

**Specific Queries:**

```sql
-- Find parsing patterns that correlate with warnings
SELECT
  CASE WHEN scenario_length < 200 THEN 'short'
       WHEN scenario_length < 500 THEN 'medium'
       ELSE 'long' END AS length_bucket,
  array_agg(DISTINCT unnest(warning_types)) AS common_warnings,
  AVG(warning_count) AS avg_warnings
FROM analytics.analysis_executions
WHERE execution_kind = 'analyze'
WHERE had_warnings = TRUE
GROUP BY length_bucket;
```

#### Classification Stability

**Data to Collect:**

- Classification distribution over time
- Disambiguation trigger patterns
- User refinement correlation with classification confidence
- A/B test results for classification prompts

**Improvement Loop:**

```
1. Track classification confidence distribution
2. Identify game types with high disambiguation rates
3. Analyze scenarios that trigger disambiguation
4. Enhance rule-based classifier for those patterns
5. Measure disambiguation rate reduction
```

**Specific Queries:**

```sql
-- Classification stability by game type
SELECT
  game_type,
  AVG(classification_confidence) AS avg_confidence,
  STDDEV(classification_confidence) AS confidence_variance,
  COUNT(*) FILTER (WHERE used_llm_disambiguation) / COUNT(*)::FLOAT AS fallback_rate
FROM analytics.analysis_executions
WHERE execution_kind = 'analyze'
GROUP BY game_type
ORDER BY fallback_rate DESC;
```

#### Solution Accuracy

**Data to Collect:**

- Verification pass rates by game type and solver
- Refinement patterns suggesting solution issues
- Solver performance metrics (duration, memory)
- Edge case identification via error clustering

**Improvement Loop:**

```
1. Track verification failure patterns
2. Correlate with game characteristics
3. Identify solver weaknesses
4. Implement targeted fixes
5. Measure verification improvement
```

#### Verification Reliability

**Data to Collect:**

- Verification scope coverage (what % of solutions get verified)
- Verification duration patterns
- False positive/negative indicators (via user feedback proxy)

**Specific Queries:**

```sql
-- Verification coverage and reliability
SELECT
  verification_scope,
  COUNT(*) AS total,
  COUNT(*) FILTER (WHERE verification_status = 'verified') AS verified,
  AVG(verify_duration_ms) AS avg_verify_time
FROM analytics.analysis_executions
WHERE execution_kind = 'analyze'
GROUP BY verification_scope;
```

#### Explanation Clarity

**Data to Collect:**

- Explanation section engagement (expand/collapse patterns)
- Dwell time per section
- Correlation between explanation engagement and user confusion signals
- Which sections are most/least read

**Improvement Loop:**

```
1. Track section-level engagement metrics
2. Identify low-engagement sections
3. Correlate with confusion signals
4. Iterate on explanation prompts
5. Measure engagement improvement
```

**Specific Queries:**

```sql
-- Explanation section effectiveness
SELECT
  (properties->>'section_name') AS section_name,
  COUNT(*) FILTER (WHERE name = 'explanation_section_expanded') AS total_expansions,
  AVG((properties->>'dwell_time_ms')::int) FILTER (
    WHERE name = 'explanation_section_collapsed' AND (properties ? 'dwell_time_ms')
  ) AS avg_dwell_time,
  COUNT(*) FILTER (
    WHERE name = 'explanation_section_collapsed'
      AND (properties ? 'dwell_time_ms')
      AND (properties->>'dwell_time_ms')::int > 10000
  ) / NULLIF(
    COUNT(*) FILTER (WHERE name = 'explanation_section_collapsed' AND (properties ? 'dwell_time_ms')),
    0
  )::FLOAT AS deep_read_rate
FROM analytics.events
WHERE name IN ('explanation_section_expanded','explanation_section_collapsed')
GROUP BY (properties->>'section_name')
ORDER BY deep_read_rate DESC;
```

#### Visualization Effectiveness

**Data to Collect:**

- Visualization type engagement rates
- Interaction depth by viz type
- Correlation between viz engagement and outcome quality
- Which visualizations users expand vs. skip

**Specific Queries:**

```sql
-- Visualization engagement by type
SELECT
  COALESCE(properties->>'viz_type', 'unknown') AS viz_type,
  COUNT(DISTINCT analysis_id) AS analyses_with_viz,
  COUNT(*) AS total_interactions,
  COUNT(*) / NULLIF(COUNT(DISTINCT analysis_id), 0)::FLOAT AS avg_interactions_per_analysis
FROM analytics.events
WHERE name = 'visualization_interacted'
GROUP BY COALESCE(properties->>'viz_type', 'unknown')
ORDER BY avg_interactions_per_analysis DESC;
```

---

## 7. Implementation Architecture

### Integration Points

```mermaid
flowchart TB
    subgraph Frontend
        UI[React Components]
        Track[Analytics Tracker]
    end
    
    subgraph Backend
        API[FastAPI]
        Pipeline[Analysis Pipeline]
        Logger[Analytics Logger]
    end
    
    subgraph Supabase
        DB[(PostgreSQL)]
        RT[Realtime]
        Edge[Edge Functions]
    end
    
    UI -->|User Events| Track
    Track -->|Batch Events| Edge
    Edge -->|Insert| DB
    
    Pipeline -->|Pipeline Events| Logger
    Logger -->|Direct Insert| DB
    
    DB -->|Subscribe| RT
    RT -->|Live Metrics| Dashboard[Admin Dashboard]
```



### Backend Integration

Add to [backend/src/api/dependencies.py](backend/src/api/dependencies.py):

- Supabase client singleton
- Analytics logger dependency

Add to [backend/src/core/analyzer.py](backend/src/core/analyzer.py):

- Stage completion logging
- Error event logging
- Analysis summary logging

### Frontend Integration

Add to [frontend/src/lib/](frontend/src/lib/):

- `analytics.ts` - Core tracking functions
- Event batching and queuing
- Session management

Instrument in components:

- [frontend/src/app/page.tsx](frontend/src/app/page.tsx) - Input events
- [frontend/src/components/results/results-page-content.tsx](frontend/src/components/results/results-page-content.tsx) - Result interactions
- [frontend/src/components/results/assumption-sliders.tsx](frontend/src/components/results/assumption-sliders.tsx) - What-if events
- [frontend/src/components/visualization/](frontend/src/components/visualization/) - Viz interactions

---

## 8. Risks and Mitigations


| Risk                                    | Likelihood | Impact | Mitigation                                        |
| --------------------------------------- | ---------- | ------ | ------------------------------------------------- |
| Performance degradation from logging    | Medium     | Medium | Async batching, sampling for high-volume events   |
| Storage costs scaling                   | Low        | Low    | Aggressive retention policies, aggregation        |
| Privacy compliance issues               | Medium     | High   | Anonymization by default, no PII storage          |
| Query performance degradation           | Medium     | Medium | Proper indexing, materialized views, partitioning |
| Supabase service disruption             | Low        | Medium | Graceful degradation, local queue fallback        |
| Over-instrumentation maintenance burden | Medium     | Medium | Event taxonomy discipline, regular audit          |


---

## 9. Recommended Implementation Phases

**Phase 1: Foundation (Core infrastructure)**

- Supabase project setup
- Core schemas + RLS policies (tier-1 analytics, diagnostics, tier-2 private)
- Edge ingestion function skeleton + validation rules
- Minimal backend correlation support (request_id + analysis_id alignment)

**Phase 2: Frontend Instrumentation**

- Analytics tracker module (stable `user_id`, rotating `client_session_id`, batching, sampling, offline queue)
- Event ingestion for key user actions (submit, results view, what-if refine, export)

**Phase 3: Deep Pipeline Integration**

- Backend diagnostics logging (stage timings/outcomes) correlated to `analysis_id`
- Error correlation (tier-1 normalized codes + diagnostics table detail)
- Refinement tracking + parameter deltas

**Phase 4: Dashboards and Insights**

- Views/materialized views for the exact KPIs Wraith needs (users/sessions/analyses/conversions, stage latency, verification rate, warning rate)
- Alerts/health checks built on diagnostics tables (optional)

**Phase 5: ML Pipeline Integration**

- Classification accuracy feedback loop
- Prompt/pipeline A/B testing infrastructure (opt-in; requires experiment assignment field)
- Automated regression detection

---

## 10. Critical Review (Weaknesses, Hidden Assumptions, Structural Risks)

### Architectural principles checklist

- Data modeling consistency:
  - Enforced by distinct entities: `users`, `client_sessions`, `analysis_sessions` (stable analysis_id), `analysis_executions` (iterations), and `events`.
  - Avoids the common pitfall of “analysis_id == session_id == visit”.
- Separation of concerns:
  - `analytics` (tier-1 behavior + non-sensitive pipeline outcomes) vs `diagnostics` (restricted error detail) vs `analytics_private` (tier-2 sensitive samples).
- Scalability and maintainability:
  - Batching + sampling for events, versioned event schema, and optional partitioning plan (expand/contract).
  - Keeps core facts structured (`analysis_executions`) rather than forcing everything into JSON events.
- Observability and diagnostics:
  - Correlation by `request_id` + `analysis_id` + (execution `iteration`) enables end-to-end tracing.
  - Tier-1 uses normalized `error_kind`/`error_code`; diagnostics stores detailed messages.
- Privacy and compliance safety:
  - Two-tier privacy model with strict tier boundaries and short retention for tier-2.
  - Scenario fingerprinting via server-side HMAC; no raw IP persistence; property allowlist at ingestion.

### Hidden assumptions to validate early

- Supabase feature availability:
  - Do not assume pg_cron; pick a supported scheduling mechanism for cleanup and MV refresh.
- Client correlation propagation:
  - Backend must receive `user_id` and `client_session_id` (headers or body) for proper correlation.
- Data type alignment:
  - Backend `AnalysisResult.session_id` must be a UUID v4 string (validate/parse) to store as UUID.
- Consent and opt-in:
  - Tier-2 sampling must be explicitly enabled and auditable; consent_state should be enforced by ingestion.

### Structural risks and mitigations

1. Session model mismatch risk:

- Risk: “session == analysis run” inflates sessions and breaks funnels.
- Mitigation: enforce `user_id` + `client_session_id` + `analysis_id` separation.

1. Refinement overwrite risk (Wraith-specific):

- Risk: `/refine` reuses `analysis_id`; storing only one row per analysis_id overwrites history.
- Mitigation: store executions separately (`analysis_executions` with `iteration`), and store parameter deltas in `refinements`.

1. Scheduler/cron assumptions:

- Risk: retention cleanup and MV refresh examples may not be runnable as written.
- Mitigation: treat scheduling as an operational decision; implement via supported scheduled functions or external job runner.

1. Privacy creep risk:

- Risk: scenario text or structured context leaks into tier-1 event properties.
- Mitigation: ingestion allowlist + payload size limits + explicit tier-2 tables with strict access and retention.

1. RLS/policy misconfiguration risk:

- Risk: incorrect RLS can expose analytics or block ingestion.
- Mitigation: “deny by default”, no direct client table writes, all inserts via Edge Function service role, and automated policy tests.

1. JSONB bloat and query drift:

- Risk: unbounded `properties` leads to storage bloat and unstable analytics queries.
- Mitigation: keep core fields structured; constrain properties; version events; promote frequently-used fields to columns.

1. Key management / HMAC rotation:

- Risk: rotating the HMAC key breaks long-term joins on scenario_hmac.
- Mitigation: version the HMAC key (store `scenario_hmac_key_version`) or accept windowed comparability.

1. Reliability/backpressure risk:

- Risk: ingestion failures degrade UX if synchronous.
- Mitigation: async batching, retries, offline queue, and graceful degradation (analytics never blocks core analysis).

