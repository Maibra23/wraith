# Wraith Supabase Analytics Documentation

## Current Configuration

| Setting | Value |
|---------|-------|
| **Project ID** | `dfcdhlmrwsmwicckbirq` |
| **Region** | `eu-west-3` (Paris) |
| **Project URL** | `https://dfcdhlmrwsmwicckbirq.supabase.co` |
| **Edge Function** | `ingest-events` (deployed, active) |
| **Schemas** | `analytics`, `diagnostics`, `analytics_private` |
| **Tables** | 8 tables with RLS enabled |
| **Materialized Views** | 3 (daily_metrics, game_type_metrics, pipeline_stage_metrics) |
| **Functions** | 10 (with secure search_path) |

### Edge Function URL
```
https://dfcdhlmrwsmwicckbirq.supabase.co/functions/v1/ingest-events
```

### Abuse limits

The function is called with the public anon key, so anyone can reach it. It refuses
bodies over 64 KB, accepts 30 requests a minute per visitor address (counted per warm
instance) and checks that `user_id` and `client_session_id` are UUIDs. Set the site's
origins so other websites cannot send events from their visitors' browsers:

```bash
supabase secrets set ALLOWED_ORIGINS=https://your-site.vercel.app
supabase functions deploy ingest-events
```

Without `ALLOWED_ORIGINS` every origin is accepted and the function logs a warning.
The guards are tested with `node --test supabase/functions/_shared/guard.test.ts`.

---

## Table of Contents
1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Schema Design](#schema-design)
4. [Event Taxonomy](#event-taxonomy)
5. [Privacy Model](#privacy-model)
6. [Integration Guide](#integration-guide)
7. [Query Reference](#query-reference)
8. [Maintenance Procedures](#maintenance-procedures)
9. [Dashboard Setup](#dashboard-setup)
10. [Troubleshooting](#troubleshooting)

---

## Overview

The Wraith Analytics system is a comprehensive behavioral intelligence platform built on Supabase, designed to:

- **Track User Behavior**: Session lifecycle, navigation patterns, feature engagement
- **Monitor Pipeline Performance**: Stage timings, success rates, latency percentiles
- **Improve LLM Quality**: Classification accuracy, disambiguation rates, explanation effectiveness
- **Enable A/B Testing**: Experiment infrastructure for prompt and model improvements
- **Detect Regressions**: Automated alerts for performance degradation

### Key Features

| Feature | Description |
|---------|-------------|
| Two-tier privacy | Tier-1 non-sensitive + Tier-2 restricted samples |
| Event batching | Client-side batching with offline queue |
| Pipeline correlation | user_id → client_session_id → analysis_id → execution |
| Materialized views | Pre-aggregated metrics for dashboard performance |
| GDPR compliance | Export and deletion functions built-in |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         FRONTEND                                 │
│  ┌──────────────────┐    ┌──────────────────┐                   │
│  │  Analytics.ts    │    │  React Hooks     │                   │
│  │  - Event queue   │    │  - useDwellTime  │                   │
│  │  - Batching      │    │  - useTracking   │                   │
│  │  - Offline store │    │                  │                   │
│  └────────┬─────────┘    └──────────────────┘                   │
│           │                                                      │
└───────────┼──────────────────────────────────────────────────────┘
            │ POST /functions/v1/ingest-events
            ▼
┌─────────────────────────────────────────────────────────────────┐
│                    SUPABASE EDGE FUNCTION                        │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  ingest-events                                            │   │
│  │  - Validate events                                        │   │
│  │  - Sanitize properties                                    │   │
│  │  - Enrich with country_code                               │   │
│  │  - Batch insert                                           │   │
│  └──────────────────────────────────────────────────────────┘   │
└───────────┬──────────────────────────────────────────────────────┘
            │
            ▼
┌─────────────────────────────────────────────────────────────────┐
│                      SUPABASE POSTGRES                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐   │
│  │  analytics   │  │ diagnostics  │  │  analytics_private   │   │
│  │  (Tier-1)    │  │ (Errors)     │  │  (Tier-2)            │   │
│  │  - users     │  │ - error_     │  │  - scenario_samples  │   │
│  │  - sessions  │  │   events     │  │                      │   │
│  │  - events    │  │              │  │                      │   │
│  │  - executions│  │              │  │                      │   │
│  └──────────────┘  └──────────────┘  └──────────────────────┘   │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  Materialized Views                                       │   │
│  │  - daily_metrics, game_type_metrics, pipeline_stage_...  │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
            │
            ▼
┌─────────────────────────────────────────────────────────────────┐
│                         BACKEND                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  AnalyticsLogger                                          │   │
│  │  - Pipeline stage timing                                  │   │
│  │  - Error correlation                                      │   │
│  │  - Execution recording                                    │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

---

## Schema Design

### Identity Model

```
user_id (stable)
    │
    └── client_session_id (visit/tab)
            │
            └── analysis_id (backend session)
                    │
                    └── execution_id (each pipeline run)
```

### Core Tables

#### `analytics.users`
Stable anonymous user identity.

```sql
user_id UUID PRIMARY KEY          -- Client-generated, stored in localStorage
created_at TIMESTAMPTZ
first_seen_at TIMESTAMPTZ
last_seen_at TIMESTAMPTZ
consent_state TEXT                -- unknown, granted, denied, partial
```

#### `analytics.client_sessions`
Browser session lifecycle.

```sql
client_session_id UUID PRIMARY KEY  -- Rotates on 30min inactivity
user_id UUID                        -- FK to users
started_at TIMESTAMPTZ
ended_at TIMESTAMPTZ
duration_ms INTEGER
entry_path TEXT
referrer TEXT
device_family TEXT                  -- mobile, tablet, desktop
os_family TEXT                      -- Windows, macOS, Linux, etc.
browser_family TEXT                 -- Chrome, Firefox, Safari, etc.
country_code CHAR(2)                -- ISO country code
page_views INTEGER
events_count INTEGER
analyses_count INTEGER
converted BOOLEAN
conversion_types TEXT[]
```

#### `analytics.analysis_sessions`
Container for analysis runs.

```sql
analysis_id UUID PRIMARY KEY        -- From backend AnalysisResult.session_id
client_session_id UUID
user_id UUID
created_at TIMESTAMPTZ
last_updated_at TIMESTAMPTZ
current_iteration INTEGER           -- Increments on each refine
```

#### `analytics.analysis_executions`
Individual pipeline runs with full metrics.

```sql
execution_id UUID PRIMARY KEY
analysis_id UUID                    -- FK to analysis_sessions
iteration INTEGER                   -- 0 = initial, 1+ = refine
execution_kind TEXT                 -- analyze | refine

-- Correlation
request_id TEXT
api_route TEXT

-- Scenario fingerprint (non-sensitive)
scenario_hmac TEXT                  -- HMAC-SHA256, not raw text
scenario_length INTEGER

-- Pipeline timings (ms)
parse_duration_ms INTEGER
classify_duration_ms INTEGER
solve_duration_ms INTEGER
verify_duration_ms INTEGER
explain_duration_ms INTEGER
total_duration_ms INTEGER

-- Classification
game_type TEXT
classification_confidence REAL
used_llm_disambiguation BOOLEAN

-- Verification
verification_status TEXT            -- verified, partial, failed, skipped
verification_is_valid BOOLEAN

-- Quality signals
warning_count INTEGER
warning_types TEXT[]
success BOOLEAN
error_kind TEXT
error_code TEXT
```

#### `analytics.events`
Generic behavioral event log.

```sql
event_id UUID PRIMARY KEY
user_id UUID
client_session_id UUID
analysis_id UUID                    -- Nullable for non-analysis events
event_time TIMESTAMPTZ
origin TEXT                         -- frontend, backend, edge
category TEXT                       -- navigation, input, results, etc.
name TEXT                           -- page_view, analysis_submitted, etc.
page_path TEXT
component TEXT
schema_version INTEGER
properties JSONB                    -- Non-sensitive only
```

---

## Event Taxonomy

### Categories

| Category | Description | Example Events |
|----------|-------------|----------------|
| `navigation` | Page views and routing | page_view, session_start, session_end |
| `input` | User input actions | scenario_input_start, analysis_submitted |
| `results` | Result viewing | recommendation_viewed |
| `visualization` | Chart interactions | visualization_tab_changed, visualization_interacted |
| `explanation` | Explanation engagement | explanation_section_expanded, tooltip_viewed |
| `what_if` | What-if explorer | slider_adjusted, refinement_triggered |
| `export` | Export actions | export_initiated, export_completed |
| `error` | Client-side errors | validation_error, network_error |
| `pipeline` | Backend pipeline events | parse_completed, solve_completed |

### Event Properties

Properties vary by event type. Common patterns:

```typescript
// Navigation
{ path: string, referrer: string }

// Visualization
{ viz_type: string, interaction_type: string }

// What-if
{ param_name: string, old_value: number, new_value: number }

// Explanation
{ section_name: string, dwell_time_ms: number }

// Export
{ format: string, file_size: number }
```

---

## Privacy Model

### Two-Tier Architecture

**Tier-1 (analytics.*, diagnostics.*)**
- Non-sensitive behavioral data
- Scenario fingerprinted via HMAC (no raw text)
- 90-day event retention, 1-year execution retention
- Used for product analytics and pipeline monitoring

**Tier-2 (analytics_private.*)**
- Restricted sensitive samples
- Redacted scenario snippets (opt-in only)
- 7-30 day strict retention
- Used for QA and model improvement

### Data Minimization

| Data Type | Tier-1 | Tier-2 |
|-----------|--------|--------|
| Scenario text | HMAC only | Redacted samples |
| Game context | Aggregates (num_players, etc.) | Redacted structured |
| User input | Character count only | Never |
| IP address | Country code only | Never |
| Timestamps | Yes | Yes |
| Performance metrics | Yes | N/A |

### GDPR Functions

```sql
-- Export all user data
SELECT analytics.export_user_data('user-uuid-here');

-- Delete all user data
SELECT analytics.delete_user_data('user-uuid-here');
```

---

## Integration Guide

### Frontend Setup

1. **Environment Variables**
```env
NEXT_PUBLIC_SUPABASE_URL=https://dfcdhlmrwsmwicckbirq.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=REDACTED_SUPABASE_ANON_KEY
NEXT_PUBLIC_ANALYTICS_ENABLED=true
```

2. **Initialize Analytics**
```typescript
import analytics from '@/lib/analytics';

// Auto-initializes on client side
// Or manually:
await analytics.init();
```

3. **Track Events**
```typescript
import { track, trackAnalysisSubmitted, trackExport } from '@/lib/analytics';

// Generic tracking
track('visualization', 'chart_zoomed', { zoom_level: 2 });

// Convenience methods
trackAnalysisSubmitted(scenario.length, wordCount);
trackExport('pdf', fileSize);
```

4. **Use React Hooks**
```typescript
import { useDwellTime, useSliderTracking } from '@/lib/analytics-hooks';

// Track section dwell time
const [expanded, setExpanded] = useState(false);
useDwellTime('equilibrium-explanation', expanded);

// Track slider interactions
const { onValueChange } = useSliderTracking('discount_rate');
```

### Backend Setup

1. **Environment Variables**
```env
SUPABASE_URL=https://dfcdhlmrwsmwicckbirq.supabase.co
SUPABASE_SERVICE_KEY=your-service-role-key  # Get from Supabase Dashboard > Settings > API
ANALYTICS_ENABLED=true
ANALYTICS_HMAC_KEY=wraith-analytics-hmac-secret-2024
```

2. **Track Pipeline Execution**
```python
from backend.src.analytics import get_analytics_logger, ExecutionKind

logger = get_analytics_logger()

async with logger.track_execution(
    analysis_id=result.session_id,
    user_id=headers.get('x-user-id'),
    client_session_id=headers.get('x-client-session-id'),
    execution_kind=ExecutionKind.ANALYZE,
    scenario=scenario,
) as tracker:
    # Parse
    timer = tracker.start_stage('parse')
    game_context = await parse(scenario)
    tracker.end_stage('parse')
    tracker.record_parse(num_players=len(game_context.players), num_payoffs=...)

    # Classify
    timer = tracker.start_stage('classify')
    classification = classify(game_context)
    tracker.end_stage('classify')
    tracker.record_classify(game_type=classification.game_type, confidence=0.95)

    # ... continue pipeline
```

---

## Query Reference

### Pipeline Health (Last 24 Hours)

```sql
SELECT * FROM analytics.get_pipeline_health(24);
```

Returns:
| Column | Description |
|--------|-------------|
| total_executions | Total pipeline runs |
| success_rate | % successful |
| avg_duration_ms | Average latency |
| p50/p95/p99_duration_ms | Latency percentiles |
| error_rate | % failed |
| verification_rate | % verified |
| disambiguation_rate | % requiring LLM fallback |

### Game Type Metrics

```sql
SELECT * FROM analytics.game_type_metrics;
```

### Daily Metrics

```sql
SELECT * FROM analytics.daily_metrics ORDER BY date DESC LIMIT 30;
```

### Engagement Funnel

```sql
SELECT
    date,
    sessions_started,
    sessions_submitted,
    sessions_completed,
    sessions_exported,
    submit_rate,
    completion_rate,
    export_rate
FROM analytics.engagement_funnel
WHERE date > NOW() - INTERVAL '30 days'
ORDER BY date DESC;
```

### Detect Regressions

```sql
SELECT * FROM analytics.detect_regressions(
    p_baseline_days := 7,
    p_current_days := 1,
    p_threshold_percent := 10
);
```

### Classification Quality by Game Type

```sql
SELECT
    game_type,
    week,
    avg_confidence,
    disambiguation_rate,
    refinement_rate
FROM analytics.classification_quality
WHERE week > NOW() - INTERVAL '8 weeks'
ORDER BY game_type, week DESC;
```

---

## Maintenance Procedures

### Refresh Materialized Views

Run every 15 minutes via scheduled function or external job:

```sql
SELECT analytics.refresh_all_views();
```

### Data Retention Cleanup

Run daily:

```sql
SELECT * FROM analytics.cleanup_old_data();
```

Returns counts of deleted records from each table.

### Manual Cleanup

```sql
-- Delete old events (older than 90 days)
DELETE FROM analytics.events WHERE event_time < NOW() - INTERVAL '90 days';

-- Delete old tier-2 samples (older than 30 days)
DELETE FROM analytics_private.scenario_samples WHERE created_at < NOW() - INTERVAL '30 days';
```

### Index Maintenance

```sql
-- Reindex if needed (run during low traffic)
REINDEX INDEX CONCURRENTLY idx_events_session_time;
REINDEX INDEX CONCURRENTLY idx_exec_created;
```

---

## Dashboard Setup

### Grafana Data Source

1. Add PostgreSQL data source pointing to Supabase
2. Use connection pooler URL for read replicas
3. Set query timeout to 30s

### Key Dashboard Panels

1. **Request Rate** - `SELECT * FROM analytics.hourly_activity`
2. **Success Rate** - From `get_pipeline_health()`
3. **Latency Percentiles** - From `pipeline_stage_metrics`
4. **Error Distribution** - From `error_distribution`
5. **Engagement Funnel** - From `engagement_funnel`
6. **Game Type Breakdown** - From `game_type_metrics`

### Alerts

Configure alerts for:
- Success rate < 95%
- P95 latency > 10s
- Error rate > 5%
- Disambiguation rate increase > 20%

---

## Troubleshooting

### Events Not Recording

1. Check `ANALYTICS_ENABLED=true` in environment
2. Verify Supabase URL and keys are correct
3. Check browser console for errors
4. Verify Edge Function is deployed

### High Latency Queries

1. Ensure materialized views are being refreshed
2. Check index usage: `EXPLAIN ANALYZE SELECT ...`
3. Consider partitioning events table by month

### Missing Data

1. Check event validation in Edge Function logs
2. Verify user_id and client_session_id are being sent
3. Check RLS policies aren't blocking inserts

### HMAC Key Rotation

When rotating the HMAC key:
1. Add `scenario_hmac_key_version` to track which key was used
2. Update `ANALYTICS_HMAC_KEY` environment variable
3. Previous HMACs will no longer match (accept windowed comparability)

---

## Appendix: Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `SUPABASE_URL` | Yes | Supabase project URL |
| `SUPABASE_SERVICE_KEY` | Backend | Service role key |
| `NEXT_PUBLIC_SUPABASE_URL` | Frontend | Same as SUPABASE_URL |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Frontend | Anon/public key |
| `ANALYTICS_ENABLED` | No | Enable/disable (default: false) |
| `ANALYTICS_HMAC_KEY` | Recommended | Secret key for scenario hashing |
