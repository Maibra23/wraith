-- =============================================================================
-- Wraith Analytics - Materialized Views and Aggregations
-- Phase 4: Dashboard queries and metrics
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Daily Metrics (refresh every 15 minutes)
-- -----------------------------------------------------------------------------
CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.daily_metrics AS
SELECT
    DATE_TRUNC('day', created_at) AS date,
    COUNT(DISTINCT user_id) AS unique_users,
    COUNT(DISTINCT client_session_id) AS client_sessions,
    COUNT(DISTINCT analysis_id) AS analyses,
    COUNT(*) AS executions,
    COUNT(*) FILTER (WHERE execution_kind = 'analyze') AS initial_analyses,
    COUNT(*) FILTER (WHERE execution_kind = 'refine') AS refinements,
    AVG(total_duration_ms) AS avg_duration_ms,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY total_duration_ms) AS p50_duration_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY total_duration_ms) AS p95_duration_ms,
    PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY total_duration_ms) AS p99_duration_ms,
    COUNT(*) FILTER (WHERE verification_status = 'verified') AS verified_count,
    COUNT(*) FILTER (WHERE had_warnings) AS warning_count,
    COUNT(*) FILTER (WHERE NOT success) AS error_count,
    ARRAY_AGG(DISTINCT game_type) FILTER (WHERE game_type IS NOT NULL) AS game_types_seen
FROM analytics.analysis_executions
GROUP BY DATE_TRUNC('day', created_at);

CREATE UNIQUE INDEX IF NOT EXISTS idx_daily_metrics_date
    ON analytics.daily_metrics(date);

-- -----------------------------------------------------------------------------
-- Game Type Metrics
-- -----------------------------------------------------------------------------
CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.game_type_metrics AS
SELECT
    game_type,
    COUNT(*) AS total_executions,
    COUNT(DISTINCT user_id) AS unique_users,
    COUNT(DISTINCT analysis_id) AS unique_analyses,
    AVG(classification_confidence) AS avg_confidence,
    STDDEV(classification_confidence) AS confidence_stddev,
    AVG(total_duration_ms) AS avg_duration_ms,
    AVG(solve_duration_ms) AS avg_solve_duration_ms,
    COUNT(*) FILTER (WHERE verification_status = 'verified')::FLOAT / NULLIF(COUNT(*), 0) AS verification_rate,
    COUNT(*) FILTER (WHERE used_llm_disambiguation)::FLOAT / NULLIF(COUNT(*), 0) AS disambiguation_rate,
    COUNT(*) FILTER (WHERE had_warnings)::FLOAT / NULLIF(COUNT(*), 0) AS warning_rate,
    COUNT(*) FILTER (WHERE NOT success)::FLOAT / NULLIF(COUNT(*), 0) AS error_rate,
    AVG(num_players) AS avg_players,
    AVG(num_payoffs) AS avg_payoffs
FROM analytics.analysis_executions
WHERE game_type IS NOT NULL
GROUP BY game_type;

CREATE UNIQUE INDEX IF NOT EXISTS idx_game_type_metrics_type
    ON analytics.game_type_metrics(game_type);

-- -----------------------------------------------------------------------------
-- Pipeline Stage Performance
-- -----------------------------------------------------------------------------
CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.pipeline_stage_metrics AS
SELECT
    DATE_TRUNC('day', created_at) AS date,
    AVG(parse_duration_ms) AS avg_parse_ms,
    AVG(disambiguate_duration_ms) FILTER (WHERE disambiguate_duration_ms IS NOT NULL) AS avg_disambiguate_ms,
    AVG(classify_duration_ms) AS avg_classify_ms,
    AVG(solve_duration_ms) AS avg_solve_ms,
    AVG(verify_duration_ms) AS avg_verify_ms,
    AVG(explain_duration_ms) AS avg_explain_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY parse_duration_ms) AS p95_parse_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY classify_duration_ms) AS p95_classify_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY solve_duration_ms) AS p95_solve_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY verify_duration_ms) AS p95_verify_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY explain_duration_ms) AS p95_explain_ms
FROM analytics.analysis_executions
GROUP BY DATE_TRUNC('day', created_at);

CREATE UNIQUE INDEX IF NOT EXISTS idx_pipeline_stage_metrics_date
    ON analytics.pipeline_stage_metrics(date);

-- -----------------------------------------------------------------------------
-- Hourly Activity (for real-time dashboard)
-- -----------------------------------------------------------------------------
CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.hourly_activity AS
SELECT
    DATE_TRUNC('hour', created_at) AS hour,
    COUNT(*) AS executions,
    COUNT(DISTINCT user_id) AS unique_users,
    COUNT(DISTINCT analysis_id) AS analyses,
    AVG(total_duration_ms) AS avg_duration_ms,
    COUNT(*) FILTER (WHERE NOT success) AS errors
FROM analytics.analysis_executions
WHERE created_at > NOW() - INTERVAL '7 days'
GROUP BY DATE_TRUNC('hour', created_at);

CREATE UNIQUE INDEX IF NOT EXISTS idx_hourly_activity_hour
    ON analytics.hourly_activity(hour);

-- -----------------------------------------------------------------------------
-- Error Distribution
-- -----------------------------------------------------------------------------
CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.error_distribution AS
SELECT
    error_kind,
    error_code,
    game_type,
    COUNT(*) AS occurrence_count,
    COUNT(DISTINCT user_id) AS affected_users,
    COUNT(DISTINCT analysis_id) AS affected_analyses,
    MIN(created_at) AS first_seen,
    MAX(created_at) AS last_seen
FROM analytics.analysis_executions
WHERE NOT success
GROUP BY error_kind, error_code, game_type;

-- -----------------------------------------------------------------------------
-- User Engagement Funnel
-- -----------------------------------------------------------------------------
CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.engagement_funnel AS
WITH funnel_data AS (
    SELECT
        DATE_TRUNC('day', e.event_time) AS date,
        e.client_session_id,
        MAX(CASE WHEN e.name = 'session_start' THEN 1 ELSE 0 END) AS started,
        MAX(CASE WHEN e.name = 'analysis_submitted' THEN 1 ELSE 0 END) AS submitted,
        MAX(CASE WHEN e.name IN ('analysis_completed', 'recommendation_viewed') THEN 1 ELSE 0 END) AS completed,
        MAX(CASE WHEN e.name = 'visualization_interacted' THEN 1 ELSE 0 END) AS explored_viz,
        MAX(CASE WHEN e.name IN ('slider_adjusted', 'refinement_triggered') THEN 1 ELSE 0 END) AS used_whatif,
        MAX(CASE WHEN e.name = 'export_completed' THEN 1 ELSE 0 END) AS exported
    FROM analytics.events e
    GROUP BY DATE_TRUNC('day', e.event_time), e.client_session_id
)
SELECT
    date,
    COUNT(*) AS total_sessions,
    SUM(started) AS sessions_started,
    SUM(submitted) AS sessions_submitted,
    SUM(completed) AS sessions_completed,
    SUM(explored_viz) AS sessions_explored_viz,
    SUM(used_whatif) AS sessions_used_whatif,
    SUM(exported) AS sessions_exported,
    SUM(submitted)::FLOAT / NULLIF(SUM(started), 0) AS submit_rate,
    SUM(completed)::FLOAT / NULLIF(SUM(submitted), 0) AS completion_rate,
    SUM(explored_viz)::FLOAT / NULLIF(SUM(completed), 0) AS exploration_rate,
    SUM(used_whatif)::FLOAT / NULLIF(SUM(completed), 0) AS whatif_rate,
    SUM(exported)::FLOAT / NULLIF(SUM(completed), 0) AS export_rate
FROM funnel_data
GROUP BY date;

CREATE UNIQUE INDEX IF NOT EXISTS idx_engagement_funnel_date
    ON analytics.engagement_funnel(date);

-- -----------------------------------------------------------------------------
-- Classification Quality Tracking
-- -----------------------------------------------------------------------------
CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.classification_quality AS
SELECT
    game_type,
    DATE_TRUNC('week', created_at) AS week,
    COUNT(*) AS sample_count,
    AVG(classification_confidence) AS avg_confidence,
    STDDEV(classification_confidence) AS confidence_stddev,
    COUNT(*) FILTER (WHERE used_llm_disambiguation)::FLOAT / NULLIF(COUNT(*), 0) AS disambiguation_rate,
    -- Proxy for accuracy: low refinement rate suggests correct classification
    COUNT(DISTINCT analysis_id) FILTER (WHERE iteration > 0)::FLOAT /
        NULLIF(COUNT(DISTINCT analysis_id), 0) AS refinement_rate
FROM analytics.analysis_executions
WHERE execution_kind = 'analyze' AND game_type IS NOT NULL
GROUP BY game_type, DATE_TRUNC('week', created_at);

CREATE INDEX IF NOT EXISTS idx_classification_quality_type_week
    ON analytics.classification_quality(game_type, week);

-- -----------------------------------------------------------------------------
-- Function: Refresh all materialized views
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION analytics.refresh_all_views()
RETURNS void AS $$
BEGIN
    REFRESH MATERIALIZED VIEW CONCURRENTLY analytics.daily_metrics;
    REFRESH MATERIALIZED VIEW CONCURRENTLY analytics.game_type_metrics;
    REFRESH MATERIALIZED VIEW CONCURRENTLY analytics.pipeline_stage_metrics;
    REFRESH MATERIALIZED VIEW CONCURRENTLY analytics.hourly_activity;
    REFRESH MATERIALIZED VIEW analytics.error_distribution;
    REFRESH MATERIALIZED VIEW CONCURRENTLY analytics.engagement_funnel;
    REFRESH MATERIALIZED VIEW analytics.classification_quality;
END;
$$ LANGUAGE plpgsql;

-- -----------------------------------------------------------------------------
-- Function: Get pipeline health summary
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION analytics.get_pipeline_health(
    p_hours INTEGER DEFAULT 24
)
RETURNS TABLE(
    total_executions BIGINT,
    success_rate NUMERIC,
    avg_duration_ms NUMERIC,
    p50_duration_ms NUMERIC,
    p95_duration_ms NUMERIC,
    p99_duration_ms NUMERIC,
    error_rate NUMERIC,
    warning_rate NUMERIC,
    verification_rate NUMERIC,
    disambiguation_rate NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        COUNT(*)::BIGINT AS total_executions,
        ROUND(COUNT(*) FILTER (WHERE ae.success)::NUMERIC / NULLIF(COUNT(*), 0), 4) AS success_rate,
        ROUND(AVG(ae.total_duration_ms)::NUMERIC, 2) AS avg_duration_ms,
        ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY ae.total_duration_ms)::NUMERIC, 2) AS p50_duration_ms,
        ROUND(PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY ae.total_duration_ms)::NUMERIC, 2) AS p95_duration_ms,
        ROUND(PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY ae.total_duration_ms)::NUMERIC, 2) AS p99_duration_ms,
        ROUND(COUNT(*) FILTER (WHERE NOT ae.success)::NUMERIC / NULLIF(COUNT(*), 0), 4) AS error_rate,
        ROUND(COUNT(*) FILTER (WHERE ae.had_warnings)::NUMERIC / NULLIF(COUNT(*), 0), 4) AS warning_rate,
        ROUND(COUNT(*) FILTER (WHERE ae.verification_status = 'verified')::NUMERIC / NULLIF(COUNT(*), 0), 4) AS verification_rate,
        ROUND(COUNT(*) FILTER (WHERE ae.used_llm_disambiguation)::NUMERIC / NULLIF(COUNT(*), 0), 4) AS disambiguation_rate
    FROM analytics.analysis_executions ae
    WHERE ae.created_at > NOW() - (p_hours || ' hours')::INTERVAL;
END;
$$ LANGUAGE plpgsql;

-- -----------------------------------------------------------------------------
-- Function: Get confusion likelihood for analyses
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION analytics.get_confusion_indicators(
    p_analysis_id UUID
)
RETURNS TABLE(
    analysis_id UUID,
    refinement_count BIGINT,
    avg_explanation_dwell_ms NUMERIC,
    explanation_expansions BIGINT,
    confusion_likelihood TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        p_analysis_id AS analysis_id,
        COUNT(r.refinement_id) AS refinement_count,
        AVG((e.properties->>'dwell_time_ms')::NUMERIC) AS avg_explanation_dwell_ms,
        COUNT(*) FILTER (WHERE e.name = 'explanation_section_expanded') AS explanation_expansions,
        CASE
            WHEN COUNT(r.refinement_id) > 3 THEN 'high'
            WHEN AVG((e.properties->>'dwell_time_ms')::NUMERIC) < 5000
                AND COUNT(*) FILTER (WHERE e.name = 'explanation_section_expanded') < 2 THEN 'medium'
            ELSE 'low'
        END AS confusion_likelihood
    FROM analytics.analysis_sessions s
    LEFT JOIN analytics.refinements r ON r.analysis_id = s.analysis_id
    LEFT JOIN analytics.events e ON e.analysis_id = s.analysis_id
        AND e.name IN ('explanation_section_expanded', 'explanation_section_collapsed')
    WHERE s.analysis_id = p_analysis_id
    GROUP BY s.analysis_id;
END;
$$ LANGUAGE plpgsql;

-- -----------------------------------------------------------------------------
-- Grant permissions
-- -----------------------------------------------------------------------------
GRANT SELECT ON analytics.daily_metrics TO service_role;
GRANT SELECT ON analytics.game_type_metrics TO service_role;
GRANT SELECT ON analytics.pipeline_stage_metrics TO service_role;
GRANT SELECT ON analytics.hourly_activity TO service_role;
GRANT SELECT ON analytics.error_distribution TO service_role;
GRANT SELECT ON analytics.engagement_funnel TO service_role;
GRANT SELECT ON analytics.classification_quality TO service_role;
