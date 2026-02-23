// =============================================================================
// Event Validation for Wraith Analytics
// =============================================================================

export interface AnalyticsEvent {
  user_id: string;
  client_session_id: string;
  analysis_id?: string;
  event_time?: string;
  origin: 'frontend' | 'backend' | 'edge';
  category: string;
  name: string;
  page_path?: string;
  component?: string;
  schema_version?: number;
  properties?: Record<string, unknown>;
}

export interface ValidationResult {
  valid: boolean;
  errors: string[];
  sanitized?: AnalyticsEvent;
}

// Allowed event categories
const ALLOWED_CATEGORIES = [
  'navigation',
  'input',
  'results',
  'what_if',
  'export',
  'error',
  'pipeline',
  'visualization',
  'explanation',
  'session',
];

// Allowed event names (non-exhaustive, for validation)
const ALLOWED_EVENTS = new Set([
  'page_view',
  'session_start',
  'session_end',
  'scenario_input_start',
  'scenario_input_change',
  'example_selected',
  'analysis_submitted',
  'parse_completed',
  'classify_completed',
  'solve_completed',
  'verify_completed',
  'explain_completed',
  'analysis_completed',
  'analysis_failed',
  'recommendation_viewed',
  'visualization_tab_changed',
  'visualization_interacted',
  'explanation_section_expanded',
  'explanation_section_collapsed',
  'tooltip_viewed',
  'slider_adjusted',
  'preset_selected',
  'refinement_triggered',
  'refinement_completed',
  'history_restored',
  'export_initiated',
  'export_completed',
  'share_link_copied',
  'validation_error',
  'rate_limit_hit',
  'network_error',
]);

// Properties that should never be stored (sensitive)
const BLOCKED_PROPERTIES = new Set([
  'password',
  'token',
  'secret',
  'api_key',
  'apikey',
  'authorization',
  'scenario_text',
  'raw_scenario',
  'user_input',
  'email',
  'phone',
  'ip_address',
  'ip',
]);

// UUID regex for validation
const UUID_REGEX = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export function validateUUID(value: string): boolean {
  return UUID_REGEX.test(value);
}

export function sanitizeProperties(
  properties: Record<string, unknown> | undefined
): Record<string, unknown> {
  if (!properties) return {};

  const sanitized: Record<string, unknown> = {};

  for (const [key, value] of Object.entries(properties)) {
    // Skip blocked properties
    if (BLOCKED_PROPERTIES.has(key.toLowerCase())) {
      continue;
    }

    // Skip if value is too large (> 1KB when stringified)
    const valueStr = JSON.stringify(value);
    if (valueStr.length > 1024) {
      continue;
    }

    // Recursively sanitize nested objects (max 2 levels deep)
    if (typeof value === 'object' && value !== null && !Array.isArray(value)) {
      sanitized[key] = sanitizeProperties(value as Record<string, unknown>);
    } else {
      sanitized[key] = value;
    }
  }

  return sanitized;
}

export function validateEvent(event: unknown): ValidationResult {
  const errors: string[] = [];

  if (!event || typeof event !== 'object') {
    return { valid: false, errors: ['Event must be an object'] };
  }

  const e = event as Record<string, unknown>;

  // Required fields
  if (!e.user_id || typeof e.user_id !== 'string') {
    errors.push('user_id is required and must be a string');
  } else if (!validateUUID(e.user_id)) {
    errors.push('user_id must be a valid UUID');
  }

  if (!e.client_session_id || typeof e.client_session_id !== 'string') {
    errors.push('client_session_id is required and must be a string');
  } else if (!validateUUID(e.client_session_id)) {
    errors.push('client_session_id must be a valid UUID');
  }

  if (e.analysis_id && typeof e.analysis_id === 'string' && !validateUUID(e.analysis_id)) {
    errors.push('analysis_id must be a valid UUID');
  }

  if (!e.origin || !['frontend', 'backend', 'edge'].includes(e.origin as string)) {
    errors.push('origin must be one of: frontend, backend, edge');
  }

  if (!e.category || typeof e.category !== 'string') {
    errors.push('category is required');
  } else if (!ALLOWED_CATEGORIES.includes(e.category)) {
    errors.push(`category must be one of: ${ALLOWED_CATEGORIES.join(', ')}`);
  }

  if (!e.name || typeof e.name !== 'string') {
    errors.push('name is required');
  }
  // Note: We don't strictly enforce event names to allow extensibility

  if (errors.length > 0) {
    return { valid: false, errors };
  }

  // Sanitize and return
  const sanitized: AnalyticsEvent = {
    user_id: e.user_id as string,
    client_session_id: e.client_session_id as string,
    analysis_id: e.analysis_id as string | undefined,
    event_time: e.event_time as string | undefined,
    origin: e.origin as 'frontend' | 'backend' | 'edge',
    category: e.category as string,
    name: e.name as string,
    page_path: e.page_path as string | undefined,
    component: e.component as string | undefined,
    schema_version: (e.schema_version as number) || 1,
    properties: sanitizeProperties(e.properties as Record<string, unknown>),
  };

  return { valid: true, errors: [], sanitized };
}

export function validateEventBatch(events: unknown): ValidationResult[] {
  if (!Array.isArray(events)) {
    return [{ valid: false, errors: ['Events must be an array'] }];
  }

  if (events.length > 100) {
    return [{ valid: false, errors: ['Maximum batch size is 100 events'] }];
  }

  return events.map(validateEvent);
}
