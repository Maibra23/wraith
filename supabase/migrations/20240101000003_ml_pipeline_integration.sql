-- =============================================================================
-- Wraith Analytics - ML Pipeline Integration
-- Phase 5: A/B testing, regression detection, and model improvement
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Experiment Configuration Table
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics.experiments (
    experiment_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL UNIQUE,
    description TEXT,
    experiment_type TEXT NOT NULL CHECK (experiment_type IN ('prompt', 'model', 'pipeline', 'ui')),
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'running', 'paused', 'completed', 'archived')),
    start_date TIMESTAMPTZ,
    end_date TIMESTAMPTZ,
    traffic_percentage REAL NOT NULL DEFAULT 0.0 CHECK (traffic_percentage >= 0 AND traffic_percentage <= 1),
    config JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_experiments_status ON analytics.experiments(status);
CREATE INDEX idx_experiments_type ON analytics.experiments(experiment_type);

-- -----------------------------------------------------------------------------
-- Experiment Variants
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics.experiment_variants (
    variant_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    experiment_id UUID NOT NULL REFERENCES analytics.experiments(experiment_id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    is_control BOOLEAN NOT NULL DEFAULT FALSE,
    weight REAL NOT NULL DEFAULT 0.5 CHECK (weight >= 0 AND weight <= 1),
    config JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (experiment_id, name)
);

CREATE INDEX idx_variants_experiment ON analytics.experiment_variants(experiment_id);

-- -----------------------------------------------------------------------------
-- Experiment Assignments (which users are in which variants)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics.experiment_assignments (
    assignment_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    experiment_id UUID NOT NULL REFERENCES analytics.experiments(experiment_id) ON DELETE CASCADE,
    variant_id UUID NOT NULL REFERENCES analytics.experiment_variants(variant_id) ON DELETE CASCADE,
    user_id UUID NOT NULL,
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (experiment_id, user_id)
);

CREATE INDEX idx_assignments_experiment ON analytics.experiment_assignments(experiment_id);
CREATE INDEX idx_assignments_user ON analytics.experiment_assignments(user_id);
CREATE INDEX idx_assignments_variant ON analytics.experiment_assignments(variant_id);

-- -----------------------------------------------------------------------------
-- Add experiment tracking to analysis_executions
-- -----------------------------------------------------------------------------
ALTER TABLE analytics.analysis_executions
    ADD COLUMN IF NOT EXISTS experiment_id UUID REFERENCES analytics.experiments(experiment_id),
    ADD COLUMN IF NOT EXISTS variant_id UUID REFERENCES analytics.experiment_variants(variant_id);

CREATE INDEX IF NOT EXISTS idx_exec_experiment ON analytics.analysis_executions(experiment_id);
CREATE INDEX IF NOT EXISTS idx_exec_variant ON analytics.analysis_executions(variant_id);

-- -----------------------------------------------------------------------------
-- Model Performance Tracking
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics.model_performance (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_name TEXT NOT NULL,
    date DATE NOT NULL,
    metric_name TEXT NOT NULL,
    metric_value NUMERIC NOT NULL,
    sample_count INTEGER NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (model_name, date, metric_name)
);

CREATE INDEX idx_model_perf_model_date ON analytics.model_performance(model_name, date DESC);
CREATE INDEX idx_model_perf_metric ON analytics.model_performance(metric_name);

-- -----------------------------------------------------------------------------
-- Regression Alerts
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics.regression_alerts (
    alert_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    alert_type TEXT NOT NULL CHECK (alert_type IN ('accuracy', 'latency', 'error_rate', 'disambiguation_rate')),
    severity TEXT NOT NULL CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    metric_name TEXT NOT NULL,
    baseline_value NUMERIC NOT NULL,
    current_value NUMERIC NOT NULL,
    deviation_percent NUMERIC NOT NULL,
    game_type TEXT,
    model_name TEXT,
    detected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ,
    resolution_notes TEXT,
    acknowledged BOOLEAN NOT NULL DEFAULT FALSE,
    acknowledged_by TEXT,
    acknowledged_at TIMESTAMPTZ
);

CREATE INDEX idx_alerts_unresolved ON analytics.regression_alerts(detected_at DESC)
    WHERE resolved_at IS NULL;
CREATE INDEX idx_alerts_type ON analytics.regression_alerts(alert_type);
CREATE INDEX idx_alerts_severity ON analytics.regression_alerts(severity);

-- -----------------------------------------------------------------------------
-- Function: Assign user to experiment
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION analytics.assign_to_experiment(
    p_experiment_name TEXT,
    p_user_id UUID
)
RETURNS analytics.experiment_variants AS $$
DECLARE
    v_experiment analytics.experiments;
    v_variant analytics.experiment_variants;
    v_random REAL;
    v_cumulative_weight REAL := 0;
BEGIN
    -- Get experiment
    SELECT * INTO v_experiment
    FROM analytics.experiments
    WHERE name = p_experiment_name AND status = 'running';

    IF v_experiment IS NULL THEN
        RETURN NULL;
    END IF;

    -- Check if already assigned
    SELECT ev.* INTO v_variant
    FROM analytics.experiment_assignments ea
    JOIN analytics.experiment_variants ev ON ev.variant_id = ea.variant_id
    WHERE ea.experiment_id = v_experiment.experiment_id AND ea.user_id = p_user_id;

    IF v_variant IS NOT NULL THEN
        RETURN v_variant;
    END IF;

    -- Check traffic percentage
    IF random() > v_experiment.traffic_percentage THEN
        -- Not in experiment, return control
        SELECT * INTO v_variant
        FROM analytics.experiment_variants
        WHERE experiment_id = v_experiment.experiment_id AND is_control = TRUE;
        RETURN v_variant;
    END IF;

    -- Random assignment based on weights
    v_random := random();
    FOR v_variant IN
        SELECT * FROM analytics.experiment_variants
        WHERE experiment_id = v_experiment.experiment_id
        ORDER BY is_control DESC, variant_id
    LOOP
        v_cumulative_weight := v_cumulative_weight + v_variant.weight;
        IF v_random <= v_cumulative_weight THEN
            -- Assign to this variant
            INSERT INTO analytics.experiment_assignments (experiment_id, variant_id, user_id)
            VALUES (v_experiment.experiment_id, v_variant.variant_id, p_user_id);
            RETURN v_variant;
        END IF;
    END LOOP;

    -- Fallback to control
    SELECT * INTO v_variant
    FROM analytics.experiment_variants
    WHERE experiment_id = v_experiment.experiment_id AND is_control = TRUE;

    INSERT INTO analytics.experiment_assignments (experiment_id, variant_id, user_id)
    VALUES (v_experiment.experiment_id, v_variant.variant_id, p_user_id);

    RETURN v_variant;
END;
$$ LANGUAGE plpgsql;

-- -----------------------------------------------------------------------------
-- Function: Get experiment results
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION analytics.get_experiment_results(
    p_experiment_name TEXT
)
RETURNS TABLE(
    variant_name TEXT,
    is_control BOOLEAN,
    sample_count BIGINT,
    success_rate NUMERIC,
    avg_duration_ms NUMERIC,
    p95_duration_ms NUMERIC,
    verification_rate NUMERIC,
    disambiguation_rate NUMERIC,
    warning_rate NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        ev.name AS variant_name,
        ev.is_control,
        COUNT(*)::BIGINT AS sample_count,
        ROUND(COUNT(*) FILTER (WHERE ae.success)::NUMERIC / NULLIF(COUNT(*), 0), 4) AS success_rate,
        ROUND(AVG(ae.total_duration_ms)::NUMERIC, 2) AS avg_duration_ms,
        ROUND(PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY ae.total_duration_ms)::NUMERIC, 2) AS p95_duration_ms,
        ROUND(COUNT(*) FILTER (WHERE ae.verification_status = 'verified')::NUMERIC / NULLIF(COUNT(*), 0), 4) AS verification_rate,
        ROUND(COUNT(*) FILTER (WHERE ae.used_llm_disambiguation)::NUMERIC / NULLIF(COUNT(*), 0), 4) AS disambiguation_rate,
        ROUND(COUNT(*) FILTER (WHERE ae.had_warnings)::NUMERIC / NULLIF(COUNT(*), 0), 4) AS warning_rate
    FROM analytics.experiments e
    JOIN analytics.experiment_variants ev ON ev.experiment_id = e.experiment_id
    LEFT JOIN analytics.analysis_executions ae ON ae.variant_id = ev.variant_id
    WHERE e.name = p_experiment_name
    GROUP BY ev.variant_id, ev.name, ev.is_control
    ORDER BY ev.is_control DESC, ev.name;
END;
$$ LANGUAGE plpgsql;

-- -----------------------------------------------------------------------------
-- Function: Detect regressions
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION analytics.detect_regressions(
    p_baseline_days INTEGER DEFAULT 7,
    p_current_days INTEGER DEFAULT 1,
    p_threshold_percent NUMERIC DEFAULT 10
)
RETURNS TABLE(
    metric_name TEXT,
    game_type TEXT,
    baseline_value NUMERIC,
    current_value NUMERIC,
    deviation_percent NUMERIC,
    severity TEXT
) AS $$
BEGIN
    RETURN QUERY
    WITH baseline AS (
        SELECT
            ae.game_type,
            COUNT(*) FILTER (WHERE ae.success)::NUMERIC / NULLIF(COUNT(*), 0) AS success_rate,
            AVG(ae.total_duration_ms) AS avg_duration,
            COUNT(*) FILTER (WHERE ae.used_llm_disambiguation)::NUMERIC / NULLIF(COUNT(*), 0) AS disambiguation_rate,
            COUNT(*) FILTER (WHERE ae.had_warnings)::NUMERIC / NULLIF(COUNT(*), 0) AS warning_rate
        FROM analytics.analysis_executions ae
        WHERE ae.created_at BETWEEN NOW() - (p_baseline_days || ' days')::INTERVAL
            AND NOW() - (p_current_days || ' days')::INTERVAL
        GROUP BY ae.game_type
    ),
    current_period AS (
        SELECT
            ae.game_type,
            COUNT(*) FILTER (WHERE ae.success)::NUMERIC / NULLIF(COUNT(*), 0) AS success_rate,
            AVG(ae.total_duration_ms) AS avg_duration,
            COUNT(*) FILTER (WHERE ae.used_llm_disambiguation)::NUMERIC / NULLIF(COUNT(*), 0) AS disambiguation_rate,
            COUNT(*) FILTER (WHERE ae.had_warnings)::NUMERIC / NULLIF(COUNT(*), 0) AS warning_rate
        FROM analytics.analysis_executions ae
        WHERE ae.created_at > NOW() - (p_current_days || ' days')::INTERVAL
        GROUP BY ae.game_type
    )
    -- Success rate regression (decrease is bad)
    SELECT
        'success_rate'::TEXT AS metric_name,
        b.game_type,
        ROUND(b.success_rate, 4) AS baseline_value,
        ROUND(c.success_rate, 4) AS current_value,
        ROUND((b.success_rate - c.success_rate) / NULLIF(b.success_rate, 0) * 100, 2) AS deviation_percent,
        CASE
            WHEN (b.success_rate - c.success_rate) / NULLIF(b.success_rate, 0) * 100 > 20 THEN 'critical'
            WHEN (b.success_rate - c.success_rate) / NULLIF(b.success_rate, 0) * 100 > 10 THEN 'high'
            WHEN (b.success_rate - c.success_rate) / NULLIF(b.success_rate, 0) * 100 > 5 THEN 'medium'
            ELSE 'low'
        END AS severity
    FROM baseline b
    JOIN current_period c ON c.game_type = b.game_type
    WHERE (b.success_rate - c.success_rate) / NULLIF(b.success_rate, 0) * 100 > p_threshold_percent

    UNION ALL

    -- Latency regression (increase is bad)
    SELECT
        'avg_duration'::TEXT AS metric_name,
        b.game_type,
        ROUND(b.avg_duration, 2) AS baseline_value,
        ROUND(c.avg_duration, 2) AS current_value,
        ROUND((c.avg_duration - b.avg_duration) / NULLIF(b.avg_duration, 0) * 100, 2) AS deviation_percent,
        CASE
            WHEN (c.avg_duration - b.avg_duration) / NULLIF(b.avg_duration, 0) * 100 > 50 THEN 'critical'
            WHEN (c.avg_duration - b.avg_duration) / NULLIF(b.avg_duration, 0) * 100 > 25 THEN 'high'
            WHEN (c.avg_duration - b.avg_duration) / NULLIF(b.avg_duration, 0) * 100 > 10 THEN 'medium'
            ELSE 'low'
        END AS severity
    FROM baseline b
    JOIN current_period c ON c.game_type = b.game_type
    WHERE (c.avg_duration - b.avg_duration) / NULLIF(b.avg_duration, 0) * 100 > p_threshold_percent

    UNION ALL

    -- Disambiguation rate regression (increase is bad)
    SELECT
        'disambiguation_rate'::TEXT AS metric_name,
        b.game_type,
        ROUND(b.disambiguation_rate, 4) AS baseline_value,
        ROUND(c.disambiguation_rate, 4) AS current_value,
        ROUND((c.disambiguation_rate - b.disambiguation_rate) / NULLIF(b.disambiguation_rate, 0) * 100, 2) AS deviation_percent,
        CASE
            WHEN (c.disambiguation_rate - b.disambiguation_rate) / NULLIF(b.disambiguation_rate, 0) * 100 > 50 THEN 'critical'
            WHEN (c.disambiguation_rate - b.disambiguation_rate) / NULLIF(b.disambiguation_rate, 0) * 100 > 25 THEN 'high'
            WHEN (c.disambiguation_rate - b.disambiguation_rate) / NULLIF(b.disambiguation_rate, 0) * 100 > 10 THEN 'medium'
            ELSE 'low'
        END AS severity
    FROM baseline b
    JOIN current_period c ON c.game_type = b.game_type
    WHERE b.disambiguation_rate > 0
        AND (c.disambiguation_rate - b.disambiguation_rate) / NULLIF(b.disambiguation_rate, 0) * 100 > p_threshold_percent

    ORDER BY
        CASE severity
            WHEN 'critical' THEN 1
            WHEN 'high' THEN 2
            WHEN 'medium' THEN 3
            ELSE 4
        END,
        deviation_percent DESC;
END;
$$ LANGUAGE plpgsql;

-- -----------------------------------------------------------------------------
-- Function: Record model performance metric
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION analytics.record_model_metric(
    p_model_name TEXT,
    p_metric_name TEXT,
    p_metric_value NUMERIC,
    p_sample_count INTEGER,
    p_metadata JSONB DEFAULT '{}'::jsonb
)
RETURNS void AS $$
BEGIN
    INSERT INTO analytics.model_performance (model_name, date, metric_name, metric_value, sample_count, metadata)
    VALUES (p_model_name, CURRENT_DATE, p_metric_name, p_metric_value, p_sample_count, p_metadata)
    ON CONFLICT (model_name, date, metric_name)
    DO UPDATE SET
        metric_value = p_metric_value,
        sample_count = p_sample_count,
        metadata = analytics.model_performance.metadata || p_metadata,
        created_at = NOW();
END;
$$ LANGUAGE plpgsql;

-- -----------------------------------------------------------------------------
-- RLS Policies for new tables
-- -----------------------------------------------------------------------------
ALTER TABLE analytics.experiments ENABLE ROW LEVEL SECURITY;
ALTER TABLE analytics.experiment_variants ENABLE ROW LEVEL SECURITY;
ALTER TABLE analytics.experiment_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE analytics.model_performance ENABLE ROW LEVEL SECURITY;
ALTER TABLE analytics.regression_alerts ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Service role can manage experiments"
    ON analytics.experiments FOR ALL TO service_role
    USING (true) WITH CHECK (true);

CREATE POLICY "Service role can manage variants"
    ON analytics.experiment_variants FOR ALL TO service_role
    USING (true) WITH CHECK (true);

CREATE POLICY "Service role can manage assignments"
    ON analytics.experiment_assignments FOR ALL TO service_role
    USING (true) WITH CHECK (true);

CREATE POLICY "Service role can manage model performance"
    ON analytics.model_performance FOR ALL TO service_role
    USING (true) WITH CHECK (true);

CREATE POLICY "Service role can manage alerts"
    ON analytics.regression_alerts FOR ALL TO service_role
    USING (true) WITH CHECK (true);
