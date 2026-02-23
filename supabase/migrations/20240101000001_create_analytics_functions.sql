-- =============================================================================
-- Wraith Analytics Functions
-- Phase 1: Utility functions for analytics operations
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Function: Upsert user (create or update last_seen)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION analytics.upsert_user(
    p_user_id UUID,
    p_consent_state TEXT DEFAULT 'unknown'
)
RETURNS analytics.users AS $$
DECLARE
    v_user analytics.users;
BEGIN
    INSERT INTO analytics.users (user_id, consent_state)
    VALUES (p_user_id, p_consent_state)
    ON CONFLICT (user_id) DO UPDATE SET
        last_seen_at = NOW(),
        consent_state = COALESCE(NULLIF(p_consent_state, 'unknown'), analytics.users.consent_state)
    RETURNING * INTO v_user;

    RETURN v_user;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- -----------------------------------------------------------------------------
-- Function: Upsert client session
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION analytics.upsert_client_session(
    p_client_session_id UUID,
    p_user_id UUID,
    p_entry_path TEXT DEFAULT NULL,
    p_referrer TEXT DEFAULT NULL,
    p_device_family TEXT DEFAULT NULL,
    p_os_family TEXT DEFAULT NULL,
    p_browser_family TEXT DEFAULT NULL,
    p_country_code TEXT DEFAULT NULL
)
RETURNS analytics.client_sessions AS $$
DECLARE
    v_session analytics.client_sessions;
BEGIN
    INSERT INTO analytics.client_sessions (
        client_session_id, user_id, entry_path, referrer,
        device_family, os_family, browser_family, country_code
    )
    VALUES (
        p_client_session_id, p_user_id, p_entry_path, p_referrer,
        p_device_family, p_os_family, p_browser_family, p_country_code
    )
    ON CONFLICT (client_session_id) DO UPDATE SET
        last_seen_at = NOW(),
        events_count = analytics.client_sessions.events_count + 1
    RETURNING * INTO v_session;

    RETURN v_session;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- -----------------------------------------------------------------------------
-- Function: Create analysis session
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION analytics.create_analysis_session(
    p_analysis_id UUID,
    p_client_session_id UUID,
    p_user_id UUID
)
RETURNS analytics.analysis_sessions AS $$
DECLARE
    v_session analytics.analysis_sessions;
BEGIN
    INSERT INTO analytics.analysis_sessions (analysis_id, client_session_id, user_id)
    VALUES (p_analysis_id, p_client_session_id, p_user_id)
    ON CONFLICT (analysis_id) DO UPDATE SET
        last_updated_at = NOW(),
        current_iteration = analytics.analysis_sessions.current_iteration + 1
    RETURNING * INTO v_session;

    -- Update client session analyses count
    UPDATE analytics.client_sessions
    SET analyses_count = analyses_count + 1
    WHERE client_session_id = p_client_session_id;

    RETURN v_session;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- -----------------------------------------------------------------------------
-- Function: Record analysis execution
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION analytics.record_execution(
    p_analysis_id UUID,
    p_iteration INTEGER,
    p_execution_kind TEXT,
    p_client_session_id UUID,
    p_user_id UUID,
    p_request_id TEXT DEFAULT NULL,
    p_api_route TEXT DEFAULT NULL,
    p_scenario_hmac TEXT DEFAULT NULL,
    p_scenario_length INTEGER DEFAULT NULL,
    p_parameter_updates JSONB DEFAULT '{}'::jsonb,
    p_parse_duration_ms INTEGER DEFAULT NULL,
    p_disambiguate_duration_ms INTEGER DEFAULT NULL,
    p_classify_duration_ms INTEGER DEFAULT NULL,
    p_solve_duration_ms INTEGER DEFAULT NULL,
    p_verify_duration_ms INTEGER DEFAULT NULL,
    p_explain_duration_ms INTEGER DEFAULT NULL,
    p_total_duration_ms INTEGER DEFAULT NULL,
    p_num_players INTEGER DEFAULT NULL,
    p_num_payoffs INTEGER DEFAULT NULL,
    p_game_type TEXT DEFAULT NULL,
    p_classification_confidence REAL DEFAULT NULL,
    p_used_llm_disambiguation BOOLEAN DEFAULT FALSE,
    p_solver_name TEXT DEFAULT NULL,
    p_verification_status TEXT DEFAULT NULL,
    p_verification_scope TEXT DEFAULT NULL,
    p_verification_was_checked BOOLEAN DEFAULT FALSE,
    p_verification_is_valid BOOLEAN DEFAULT NULL,
    p_model_used TEXT DEFAULT NULL,
    p_warning_count INTEGER DEFAULT 0,
    p_warning_types TEXT[] DEFAULT '{}',
    p_success BOOLEAN DEFAULT TRUE,
    p_error_kind TEXT DEFAULT NULL,
    p_error_code TEXT DEFAULT NULL
)
RETURNS analytics.analysis_executions AS $$
DECLARE
    v_execution analytics.analysis_executions;
BEGIN
    INSERT INTO analytics.analysis_executions (
        analysis_id, iteration, execution_kind,
        client_session_id, user_id,
        request_id, api_route,
        scenario_hmac, scenario_length, parameter_updates,
        parse_duration_ms, disambiguate_duration_ms, classify_duration_ms,
        solve_duration_ms, verify_duration_ms, explain_duration_ms, total_duration_ms,
        num_players, num_payoffs, game_type, classification_confidence, used_llm_disambiguation,
        solver_name, verification_status, verification_scope, verification_was_checked, verification_is_valid,
        model_used, warning_count, warning_types, had_warnings,
        success, error_kind, error_code
    )
    VALUES (
        p_analysis_id, p_iteration, p_execution_kind,
        p_client_session_id, p_user_id,
        p_request_id, p_api_route,
        p_scenario_hmac, p_scenario_length, p_parameter_updates,
        p_parse_duration_ms, p_disambiguate_duration_ms, p_classify_duration_ms,
        p_solve_duration_ms, p_verify_duration_ms, p_explain_duration_ms, p_total_duration_ms,
        p_num_players, p_num_payoffs, p_game_type, p_classification_confidence, p_used_llm_disambiguation,
        p_solver_name, p_verification_status, p_verification_scope, p_verification_was_checked, p_verification_is_valid,
        p_model_used, p_warning_count, p_warning_types, (p_warning_count > 0),
        p_success, p_error_kind, p_error_code
    )
    ON CONFLICT (analysis_id, iteration) DO UPDATE SET
        total_duration_ms = COALESCE(p_total_duration_ms, analytics.analysis_executions.total_duration_ms),
        success = p_success,
        error_kind = p_error_kind,
        error_code = p_error_code
    RETURNING * INTO v_execution;

    RETURN v_execution;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- -----------------------------------------------------------------------------
-- Function: Batch insert events
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION analytics.batch_insert_events(
    p_events JSONB
)
RETURNS INTEGER AS $$
DECLARE
    v_count INTEGER := 0;
    v_event JSONB;
BEGIN
    FOR v_event IN SELECT * FROM jsonb_array_elements(p_events)
    LOOP
        INSERT INTO analytics.events (
            user_id,
            client_session_id,
            analysis_id,
            event_time,
            origin,
            category,
            name,
            page_path,
            component,
            schema_version,
            properties
        )
        VALUES (
            (v_event->>'user_id')::UUID,
            (v_event->>'client_session_id')::UUID,
            (v_event->>'analysis_id')::UUID,
            COALESCE((v_event->>'event_time')::TIMESTAMPTZ, NOW()),
            COALESCE(v_event->>'origin', 'frontend'),
            v_event->>'category',
            v_event->>'name',
            v_event->>'page_path',
            v_event->>'component',
            COALESCE((v_event->>'schema_version')::INTEGER, 1),
            COALESCE(v_event->'properties', '{}'::jsonb)
        );
        v_count := v_count + 1;
    END LOOP;

    RETURN v_count;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- -----------------------------------------------------------------------------
-- Function: GDPR data export
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION analytics.export_user_data(p_user_id UUID)
RETURNS JSONB AS $$
DECLARE
    result JSONB;
BEGIN
    SELECT jsonb_build_object(
        'user', (SELECT row_to_json(u) FROM analytics.users u WHERE u.user_id = p_user_id),
        'client_sessions', (SELECT COALESCE(jsonb_agg(row_to_json(s)), '[]'::jsonb) FROM analytics.client_sessions s WHERE s.user_id = p_user_id),
        'analysis_sessions', (SELECT COALESCE(jsonb_agg(row_to_json(a)), '[]'::jsonb) FROM analytics.analysis_sessions a WHERE a.user_id = p_user_id),
        'analysis_executions', (SELECT COALESCE(jsonb_agg(row_to_json(x)), '[]'::jsonb) FROM analytics.analysis_executions x WHERE x.user_id = p_user_id),
        'events', (SELECT COALESCE(jsonb_agg(row_to_json(e)), '[]'::jsonb) FROM analytics.events e WHERE e.user_id = p_user_id),
        'refinements', (SELECT COALESCE(jsonb_agg(row_to_json(r)), '[]'::jsonb) FROM analytics.refinements r WHERE r.user_id = p_user_id),
        'exported_at', NOW()
    ) INTO result;

    RETURN result;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- -----------------------------------------------------------------------------
-- Function: GDPR data deletion
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION analytics.delete_user_data(p_user_id UUID)
RETURNS BOOLEAN AS $$
BEGIN
    -- Delete in correct order due to foreign key constraints
    DELETE FROM analytics.events WHERE user_id = p_user_id;
    DELETE FROM analytics.refinements WHERE user_id = p_user_id;
    DELETE FROM analytics.analysis_executions WHERE user_id = p_user_id;
    DELETE FROM analytics.analysis_sessions WHERE user_id = p_user_id;
    DELETE FROM analytics.client_sessions WHERE user_id = p_user_id;
    DELETE FROM analytics.users WHERE user_id = p_user_id;

    -- Also clean diagnostics
    DELETE FROM diagnostics.error_events WHERE user_id = p_user_id;

    RETURN TRUE;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- -----------------------------------------------------------------------------
-- Function: Retention cleanup
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION analytics.cleanup_old_data()
RETURNS TABLE(
    events_deleted BIGINT,
    executions_deleted BIGINT,
    sessions_deleted BIGINT,
    errors_deleted BIGINT,
    samples_deleted BIGINT
) AS $$
DECLARE
    v_events BIGINT;
    v_executions BIGINT;
    v_sessions BIGINT;
    v_errors BIGINT;
    v_samples BIGINT;
BEGIN
    -- Events: 90 days
    WITH deleted AS (
        DELETE FROM analytics.events
        WHERE event_time < NOW() - INTERVAL '90 days'
        RETURNING *
    )
    SELECT COUNT(*) INTO v_events FROM deleted;

    -- Executions: 1 year
    WITH deleted AS (
        DELETE FROM analytics.analysis_executions
        WHERE created_at < NOW() - INTERVAL '1 year'
        RETURNING *
    )
    SELECT COUNT(*) INTO v_executions FROM deleted;

    -- Sessions: 1 year
    WITH deleted AS (
        DELETE FROM analytics.analysis_sessions
        WHERE created_at < NOW() - INTERVAL '1 year'
        RETURNING *
    )
    SELECT COUNT(*) INTO v_sessions FROM deleted;

    -- Error events: 180 days
    WITH deleted AS (
        DELETE FROM diagnostics.error_events
        WHERE created_at < NOW() - INTERVAL '180 days'
        RETURNING *
    )
    SELECT COUNT(*) INTO v_errors FROM deleted;

    -- Scenario samples: 30 days (strict)
    WITH deleted AS (
        DELETE FROM analytics_private.scenario_samples
        WHERE created_at < NOW() - INTERVAL '30 days'
        RETURNING *
    )
    SELECT COUNT(*) INTO v_samples FROM deleted;

    RETURN QUERY SELECT v_events, v_executions, v_sessions, v_errors, v_samples;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;
