-- =============================================================================
-- Wraith Analytics Schema Migration
-- Phase 1: Foundation - Create schemas, tables, indexes, and RLS policies
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Create Schemas
-- -----------------------------------------------------------------------------
CREATE SCHEMA IF NOT EXISTS analytics;
CREATE SCHEMA IF NOT EXISTS diagnostics;
CREATE SCHEMA IF NOT EXISTS analytics_private;

-- Grant usage to authenticated and service_role
GRANT USAGE ON SCHEMA analytics TO authenticated, service_role;
GRANT USAGE ON SCHEMA diagnostics TO service_role;
GRANT USAGE ON SCHEMA analytics_private TO service_role;

-- -----------------------------------------------------------------------------
-- Tier-1: analytics.users (non-sensitive)
-- Stable anonymous user identity
-- -----------------------------------------------------------------------------
CREATE TABLE analytics.users (
    user_id UUID PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    consent_state TEXT NOT NULL DEFAULT 'unknown'
        CHECK (consent_state IN ('unknown', 'granted', 'denied', 'partial'))
);

CREATE INDEX idx_users_last_seen ON analytics.users(last_seen_at DESC);

COMMENT ON TABLE analytics.users IS 'Anonymous user identities for analytics (Tier-1, non-sensitive)';

-- -----------------------------------------------------------------------------
-- Tier-1: analytics.client_sessions (non-sensitive)
-- Browser tab/session lifecycle
-- -----------------------------------------------------------------------------
CREATE TABLE analytics.client_sessions (
    client_session_id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES analytics.users(user_id) ON DELETE CASCADE,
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
    country_code CHAR(2),
    page_views INTEGER NOT NULL DEFAULT 0,
    events_count INTEGER NOT NULL DEFAULT 0,
    analyses_count INTEGER NOT NULL DEFAULT 0,
    converted BOOLEAN NOT NULL DEFAULT FALSE,
    conversion_types TEXT[] NOT NULL DEFAULT '{}'
);

CREATE INDEX idx_client_sessions_user ON analytics.client_sessions(user_id);
CREATE INDEX idx_client_sessions_started ON analytics.client_sessions(started_at DESC);

COMMENT ON TABLE analytics.client_sessions IS 'Client session lifecycle tracking (Tier-1, non-sensitive)';

-- -----------------------------------------------------------------------------
-- Tier-1: analytics.analysis_sessions (non-sensitive)
-- Container for analysis runs (analysis_id from backend)
-- -----------------------------------------------------------------------------
CREATE TABLE analytics.analysis_sessions (
    analysis_id UUID PRIMARY KEY,
    client_session_id UUID NOT NULL REFERENCES analytics.client_sessions(client_session_id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES analytics.users(user_id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    current_iteration INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX idx_analysis_sessions_client ON analytics.analysis_sessions(client_session_id);
CREATE INDEX idx_analysis_sessions_user ON analytics.analysis_sessions(user_id);
CREATE INDEX idx_analysis_sessions_created ON analytics.analysis_sessions(created_at DESC);

COMMENT ON TABLE analytics.analysis_sessions IS 'Analysis session containers (Tier-1, non-sensitive)';

-- -----------------------------------------------------------------------------
-- Tier-1: analytics.analysis_executions (non-sensitive)
-- One row per pipeline run (initial analyze or each refine iteration)
-- -----------------------------------------------------------------------------
CREATE TABLE analytics.analysis_executions (
    execution_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id UUID NOT NULL REFERENCES analytics.analysis_sessions(analysis_id) ON DELETE CASCADE,
    iteration INTEGER NOT NULL,
    execution_kind TEXT NOT NULL CHECK (execution_kind IN ('analyze', 'refine')),

    -- Denormalized for query efficiency
    client_session_id UUID NOT NULL REFERENCES analytics.client_sessions(client_session_id),
    user_id UUID NOT NULL REFERENCES analytics.users(user_id),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Correlation/observability
    request_id TEXT,
    api_route TEXT,

    -- Scenario fingerprinting (non-sensitive)
    scenario_hmac TEXT,
    scenario_hmac_key_version INTEGER DEFAULT 1,
    scenario_length INTEGER,

    -- Refine parameters (non-sensitive)
    parameter_updates JSONB NOT NULL DEFAULT '{}'::jsonb,

    -- Pipeline stage timings (ms)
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
    verification_status TEXT CHECK (verification_status IN ('verified', 'partial', 'failed', 'skipped', NULL)),
    verification_scope TEXT,
    verification_was_checked BOOLEAN NOT NULL DEFAULT FALSE,
    verification_is_valid BOOLEAN,

    -- Model + quality signals
    model_used TEXT,
    warning_count INTEGER NOT NULL DEFAULT 0,
    warning_types TEXT[] NOT NULL DEFAULT '{}',
    had_warnings BOOLEAN NOT NULL DEFAULT FALSE,

    -- Outcome
    success BOOLEAN NOT NULL DEFAULT TRUE,
    error_kind TEXT CHECK (error_kind IN ('validation_error', 'llm_error', 'solver_error', 'internal_error', NULL)),
    error_code TEXT,

    UNIQUE (analysis_id, iteration)
);

CREATE INDEX idx_exec_analysis_iter ON analytics.analysis_executions(analysis_id, iteration DESC);
CREATE INDEX idx_exec_created ON analytics.analysis_executions(created_at DESC);
CREATE INDEX idx_exec_game_type ON analytics.analysis_executions(game_type);
CREATE INDEX idx_exec_success ON analytics.analysis_executions(success);
CREATE INDEX idx_exec_user ON analytics.analysis_executions(user_id);

COMMENT ON TABLE analytics.analysis_executions IS 'Individual pipeline executions with timings (Tier-1, non-sensitive)';

-- -----------------------------------------------------------------------------
-- Tier-1: analytics.events (non-sensitive)
-- Generic behavioral event log
-- -----------------------------------------------------------------------------
CREATE TABLE analytics.events (
    event_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES analytics.users(user_id) ON DELETE CASCADE,
    client_session_id UUID NOT NULL REFERENCES analytics.client_sessions(client_session_id) ON DELETE CASCADE,
    analysis_id UUID REFERENCES analytics.analysis_sessions(analysis_id) ON DELETE SET NULL,

    event_time TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    origin TEXT NOT NULL CHECK (origin IN ('frontend', 'backend', 'edge')),
    category TEXT NOT NULL,
    name TEXT NOT NULL,
    page_path TEXT,
    component TEXT,

    -- Versioning for schema evolution
    schema_version INTEGER NOT NULL DEFAULT 1,

    -- Non-sensitive event properties
    properties JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX idx_events_session_time ON analytics.events(client_session_id, event_time DESC);
CREATE INDEX idx_events_analysis_time ON analytics.events(analysis_id, event_time DESC);
CREATE INDEX idx_events_user_time ON analytics.events(user_id, event_time DESC);
CREATE INDEX idx_events_name_time ON analytics.events(name, event_time DESC);
CREATE INDEX idx_events_category ON analytics.events(category);
CREATE INDEX idx_events_props_gin ON analytics.events USING GIN(properties);

COMMENT ON TABLE analytics.events IS 'Behavioral event log (Tier-1, non-sensitive)';

-- -----------------------------------------------------------------------------
-- Tier-1: analytics.refinements (non-sensitive)
-- First-class refinement tracking for queryability
-- -----------------------------------------------------------------------------
CREATE TABLE analytics.refinements (
    refinement_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id UUID NOT NULL REFERENCES analytics.analysis_sessions(analysis_id) ON DELETE CASCADE,
    execution_id UUID REFERENCES analytics.analysis_executions(execution_id) ON DELETE SET NULL,
    user_id UUID NOT NULL REFERENCES analytics.users(user_id) ON DELETE CASCADE,
    client_session_id UUID NOT NULL REFERENCES analytics.client_sessions(client_session_id) ON DELETE CASCADE,
    refinement_number INTEGER NOT NULL,
    parameters_changed JSONB NOT NULL DEFAULT '{}'::jsonb,
    duration_ms INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_refinements_analysis ON analytics.refinements(analysis_id);
CREATE INDEX idx_refinements_created ON analytics.refinements(created_at DESC);

COMMENT ON TABLE analytics.refinements IS 'Refinement operations tracking (Tier-1, non-sensitive)';

-- -----------------------------------------------------------------------------
-- Diagnostics: diagnostics.error_events (restricted)
-- Backend error detail with stack traces
-- -----------------------------------------------------------------------------
CREATE TABLE diagnostics.error_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID,
    client_session_id UUID,
    analysis_id UUID,
    request_id TEXT,
    pipeline_stage TEXT,
    error_kind TEXT,
    error_message TEXT,
    stack_trace TEXT,
    context JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_error_events_created ON diagnostics.error_events(created_at DESC);
CREATE INDEX idx_error_events_analysis ON diagnostics.error_events(analysis_id);
CREATE INDEX idx_error_events_kind ON diagnostics.error_events(error_kind);

COMMENT ON TABLE diagnostics.error_events IS 'Backend error details (Restricted, service role only)';

-- -----------------------------------------------------------------------------
-- Tier-2: analytics_private.scenario_samples (restricted, short retention)
-- Sensitive scenario samples for QA/model improvement
-- -----------------------------------------------------------------------------
CREATE TABLE analytics_private.scenario_samples (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id UUID REFERENCES analytics.analysis_sessions(analysis_id) ON DELETE SET NULL,
    execution_id UUID REFERENCES analytics.analysis_executions(execution_id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    redaction_version INTEGER NOT NULL DEFAULT 1,
    scenario_redacted TEXT,
    game_context_redacted JSONB,
    labels JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX idx_scenario_samples_created ON analytics_private.scenario_samples(created_at DESC);
CREATE INDEX idx_scenario_samples_labels ON analytics_private.scenario_samples USING GIN(labels);

COMMENT ON TABLE analytics_private.scenario_samples IS 'Sensitive scenario samples (Tier-2, restricted, 30-day retention)';

-- -----------------------------------------------------------------------------
-- Enable RLS on all tables
-- -----------------------------------------------------------------------------
ALTER TABLE analytics.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE analytics.client_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE analytics.analysis_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE analytics.analysis_executions ENABLE ROW LEVEL SECURITY;
ALTER TABLE analytics.events ENABLE ROW LEVEL SECURITY;
ALTER TABLE analytics.refinements ENABLE ROW LEVEL SECURITY;
ALTER TABLE diagnostics.error_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE analytics_private.scenario_samples ENABLE ROW LEVEL SECURITY;

-- -----------------------------------------------------------------------------
-- RLS Policies: Deny by default, allow only service_role writes
-- Analytics data is write-only from edge functions (service_role)
-- -----------------------------------------------------------------------------

-- analytics.users
CREATE POLICY "Service role can manage users"
    ON analytics.users FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- analytics.client_sessions
CREATE POLICY "Service role can manage sessions"
    ON analytics.client_sessions FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- analytics.analysis_sessions
CREATE POLICY "Service role can manage analysis sessions"
    ON analytics.analysis_sessions FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- analytics.analysis_executions
CREATE POLICY "Service role can manage executions"
    ON analytics.analysis_executions FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- analytics.events
CREATE POLICY "Service role can manage events"
    ON analytics.events FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- analytics.refinements
CREATE POLICY "Service role can manage refinements"
    ON analytics.refinements FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- diagnostics.error_events (service_role only)
CREATE POLICY "Service role can manage error events"
    ON diagnostics.error_events FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- analytics_private.scenario_samples (service_role only)
CREATE POLICY "Service role can manage scenario samples"
    ON analytics_private.scenario_samples FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);
