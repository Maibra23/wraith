// =============================================================================
// Wraith Analytics Tracker
// =============================================================================
// Client-side analytics module with batching, offline queue, and sampling
// =============================================================================

import { v4 as uuidv4 } from 'uuid';

// -----------------------------------------------------------------------------
// Types
// -----------------------------------------------------------------------------

export type EventOrigin = 'frontend' | 'backend' | 'edge';

export type EventCategory =
  | 'navigation'
  | 'input'
  | 'results'
  | 'what_if'
  | 'export'
  | 'error'
  | 'pipeline'
  | 'visualization'
  | 'explanation'
  | 'session';

export interface AnalyticsEvent {
  user_id: string;
  client_session_id: string;
  analysis_id?: string;
  event_time: string;
  origin: EventOrigin;
  category: EventCategory;
  name: string;
  page_path?: string;
  component?: string;
  schema_version: number;
  properties: Record<string, unknown>;
}

export interface SessionInfo {
  entry_path?: string;
  referrer?: string;
  device_family?: string;
  os_family?: string;
  browser_family?: string;
}

interface QueuedBatch {
  events: AnalyticsEvent[];
  session_info?: SessionInfo;
  timestamp: number;
  retries: number;
}

// -----------------------------------------------------------------------------
// Configuration
// -----------------------------------------------------------------------------

const CONFIG = {
  // Batch settings
  batchSize: 10,
  batchIntervalMs: 5000, // 5 seconds
  maxRetries: 3,
  retryDelayMs: 1000,

  // Session timeout (30 minutes of inactivity)
  sessionTimeoutMs: 30 * 60 * 1000,

  // Sampling rates (0-1)
  samplingRates: {
    default: 1.0,
    mousemove: 0.1,
    scroll: 0.1,
    input_change: 0.25,
  } as Record<string, number>,

  // Storage keys
  storageKeys: {
    userId: 'wraith_user_id',
    sessionId: 'wraith_session_id',
    sessionStart: 'wraith_session_start',
    lastActivity: 'wraith_last_activity',
    offlineQueue: 'wraith_offline_queue',
  },

  // Schema version
  schemaVersion: 1,
};

// -----------------------------------------------------------------------------
// Analytics Tracker Class
// -----------------------------------------------------------------------------

class AnalyticsTracker {
  private userId: string = '';
  private clientSessionId: string = '';
  private currentAnalysisId: string | null = null;
  private eventQueue: AnalyticsEvent[] = [];
  private offlineQueue: QueuedBatch[] = [];
  private batchTimer: ReturnType<typeof setTimeout> | null = null;
  private sessionInfo: SessionInfo = {};
  private enabled: boolean = false;
  private initialized: boolean = false;
  private ingestEndpoint: string = '';

  // ---------------------------------------------------------------------------
  // Initialization
  // ---------------------------------------------------------------------------

  async init(): Promise<void> {
    if (this.initialized) return;

    // Check if analytics is enabled
    this.enabled = process.env.NEXT_PUBLIC_ANALYTICS_ENABLED === 'true';
    if (!this.enabled) {
      console.log('[Analytics] Disabled');
      return;
    }

    // Set up endpoint
    const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
    if (!supabaseUrl) {
      console.warn('[Analytics] NEXT_PUBLIC_SUPABASE_URL not set');
      this.enabled = false;
      return;
    }
    this.ingestEndpoint = `${supabaseUrl}/functions/v1/ingest-events`;

    // Initialize user and session
    this.initializeIdentity();
    this.collectSessionInfo();
    this.loadOfflineQueue();

    // Set up event listeners
    if (typeof window !== 'undefined') {
      window.addEventListener('beforeunload', () => this.flush());
      window.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'hidden') {
          this.flush();
        }
      });
      document.addEventListener('click', () => this.updateActivity());
      document.addEventListener('keydown', () => this.updateActivity());
    }

    // Start batch timer
    this.startBatchTimer();

    // Track session start
    this.track('session', 'session_start', {
      entry_path: this.sessionInfo.entry_path,
    });

    this.initialized = true;
    console.log('[Analytics] Initialized', {
      userId: this.userId,
      sessionId: this.clientSessionId,
    });
  }

  // ---------------------------------------------------------------------------
  // Identity Management
  // ---------------------------------------------------------------------------

  private initializeIdentity(): void {
    if (typeof window === 'undefined') return;

    // Get or create user ID (stable across sessions)
    let userId = localStorage.getItem(CONFIG.storageKeys.userId);
    if (!userId) {
      userId = uuidv4();
      localStorage.setItem(CONFIG.storageKeys.userId, userId);
    }
    this.userId = userId;

    // Check for session expiration
    const lastActivity = localStorage.getItem(CONFIG.storageKeys.lastActivity);
    const sessionId = sessionStorage.getItem(CONFIG.storageKeys.sessionId);

    const shouldRotateSession =
      !sessionId ||
      !lastActivity ||
      Date.now() - parseInt(lastActivity, 10) > CONFIG.sessionTimeoutMs;

    if (shouldRotateSession) {
      // Create new session
      this.clientSessionId = uuidv4();
      sessionStorage.setItem(CONFIG.storageKeys.sessionId, this.clientSessionId);
      sessionStorage.setItem(
        CONFIG.storageKeys.sessionStart,
        Date.now().toString()
      );
    } else {
      this.clientSessionId = sessionId;
    }

    this.updateActivity();
  }

  private updateActivity(): void {
    if (typeof window === 'undefined') return;
    localStorage.setItem(CONFIG.storageKeys.lastActivity, Date.now().toString());
  }

  private collectSessionInfo(): void {
    if (typeof window === 'undefined') return;

    this.sessionInfo = {
      entry_path: window.location.pathname,
      referrer: document.referrer || undefined,
      device_family: this.getDeviceFamily(),
      os_family: this.getOSFamily(),
      browser_family: this.getBrowserFamily(),
    };
  }

  private getDeviceFamily(): string {
    if (typeof navigator === 'undefined') return 'unknown';
    const ua = navigator.userAgent;
    if (/mobile/i.test(ua)) return 'mobile';
    if (/tablet|ipad/i.test(ua)) return 'tablet';
    return 'desktop';
  }

  private getOSFamily(): string {
    if (typeof navigator === 'undefined') return 'unknown';
    const ua = navigator.userAgent;
    if (/windows/i.test(ua)) return 'Windows';
    if (/macintosh|mac os/i.test(ua)) return 'macOS';
    if (/linux/i.test(ua)) return 'Linux';
    if (/android/i.test(ua)) return 'Android';
    if (/iphone|ipad|ipod/i.test(ua)) return 'iOS';
    return 'unknown';
  }

  private getBrowserFamily(): string {
    if (typeof navigator === 'undefined') return 'unknown';
    const ua = navigator.userAgent;
    if (/chrome/i.test(ua) && !/edg/i.test(ua)) return 'Chrome';
    if (/firefox/i.test(ua)) return 'Firefox';
    if (/safari/i.test(ua) && !/chrome/i.test(ua)) return 'Safari';
    if (/edg/i.test(ua)) return 'Edge';
    return 'unknown';
  }

  // ---------------------------------------------------------------------------
  // Public API
  // ---------------------------------------------------------------------------

  /**
   * Set the current analysis ID for correlation
   */
  setAnalysisId(analysisId: string | null): void {
    this.currentAnalysisId = analysisId;
  }

  /**
   * Get the current user ID
   */
  getUserId(): string {
    return this.userId;
  }

  /**
   * Get the current session ID
   */
  getSessionId(): string {
    return this.clientSessionId;
  }

  /**
   * Track an analytics event
   */
  track(
    category: EventCategory,
    name: string,
    properties: Record<string, unknown> = {},
    options: { analysisId?: string; component?: string; sample?: number } = {}
  ): void {
    if (!this.enabled) return;

    // Apply sampling
    const sampleRate =
      options.sample ?? CONFIG.samplingRates[name] ?? CONFIG.samplingRates.default;
    if (Math.random() > sampleRate) return;

    const event: AnalyticsEvent = {
      user_id: this.userId,
      client_session_id: this.clientSessionId,
      analysis_id: options.analysisId || this.currentAnalysisId || undefined,
      event_time: new Date().toISOString(),
      origin: 'frontend',
      category,
      name,
      page_path: typeof window !== 'undefined' ? window.location.pathname : undefined,
      component: options.component,
      schema_version: CONFIG.schemaVersion,
      properties: this.sanitizeProperties(properties),
    };

    this.eventQueue.push(event);

    // Flush if batch is full
    if (this.eventQueue.length >= CONFIG.batchSize) {
      this.flush();
    }
  }

  /**
   * Track a page view
   */
  trackPageView(path?: string): void {
    this.track('navigation', 'page_view', {
      path: path || (typeof window !== 'undefined' ? window.location.pathname : ''),
      referrer: typeof document !== 'undefined' ? document.referrer : '',
    });
  }

  /**
   * Track an error
   */
  trackError(
    errorKind: string,
    errorMessage: string,
    context: Record<string, unknown> = {}
  ): void {
    this.track('error', errorKind, {
      message: errorMessage,
      ...context,
    });
  }

  // ---------------------------------------------------------------------------
  // Convenience Methods for Common Events
  // ---------------------------------------------------------------------------

  trackAnalysisSubmitted(scenarioLength: number, wordCount: number): void {
    this.track('input', 'analysis_submitted', {
      scenario_length: scenarioLength,
      word_count: wordCount,
    });
  }

  trackVisualizationInteracted(
    vizType: string,
    interactionType: string,
    data?: Record<string, unknown>
  ): void {
    this.track('visualization', 'visualization_interacted', {
      viz_type: vizType,
      interaction_type: interactionType,
      ...data,
    });
  }

  trackSliderAdjusted(
    paramName: string,
    oldValue: number,
    newValue: number
  ): void {
    this.track('what_if', 'slider_adjusted', {
      param_name: paramName,
      old_value: oldValue,
      new_value: newValue,
    });
  }

  trackExplanationExpanded(sectionName: string): void {
    this.track('explanation', 'explanation_section_expanded', {
      section_name: sectionName,
    });
  }

  trackExplanationCollapsed(sectionName: string, dwellTimeMs: number): void {
    this.track('explanation', 'explanation_section_collapsed', {
      section_name: sectionName,
      dwell_time_ms: dwellTimeMs,
    });
  }

  trackRefinementTriggered(
    paramsChanged: string[],
    refinementNumber: number
  ): void {
    this.track('what_if', 'refinement_triggered', {
      params_changed: paramsChanged,
      refinement_number: refinementNumber,
    });
  }

  trackExport(format: string, fileSize?: number): void {
    this.track('export', 'export_completed', {
      format,
      file_size: fileSize,
    });
  }

  // ---------------------------------------------------------------------------
  // Batch Processing
  // ---------------------------------------------------------------------------

  private startBatchTimer(): void {
    if (this.batchTimer) {
      clearInterval(this.batchTimer);
    }
    this.batchTimer = setInterval(() => this.flush(), CONFIG.batchIntervalMs);
  }

  async flush(): Promise<void> {
    if (!this.enabled || this.eventQueue.length === 0) return;

    const events = [...this.eventQueue];
    this.eventQueue = [];

    const batch: QueuedBatch = {
      events,
      session_info: this.sessionInfo,
      timestamp: Date.now(),
      retries: 0,
    };

    await this.sendBatch(batch);
  }

  private async sendBatch(batch: QueuedBatch): Promise<void> {
    try {
      const response = await fetch(this.ingestEndpoint, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY}`,
        },
        body: JSON.stringify({
          events: batch.events,
          user_id: this.userId,
          client_session_id: this.clientSessionId,
          session_info: batch.session_info,
        }),
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      // Remove from offline queue if it was there
      this.offlineQueue = this.offlineQueue.filter(
        (q) => q.timestamp !== batch.timestamp
      );
      this.saveOfflineQueue();
    } catch (error) {
      console.warn('[Analytics] Failed to send batch:', error);

      // Add to offline queue for retry
      if (batch.retries < CONFIG.maxRetries) {
        batch.retries++;
        this.offlineQueue.push(batch);
        this.saveOfflineQueue();

        // Retry after delay
        setTimeout(
          () => this.retryOfflineQueue(),
          CONFIG.retryDelayMs * batch.retries
        );
      }
    }
  }

  private async retryOfflineQueue(): Promise<void> {
    if (this.offlineQueue.length === 0) return;

    const batch = this.offlineQueue.shift();
    if (batch) {
      await this.sendBatch(batch);
    }
  }

  // ---------------------------------------------------------------------------
  // Offline Queue Persistence
  // ---------------------------------------------------------------------------

  private loadOfflineQueue(): void {
    if (typeof localStorage === 'undefined') return;

    try {
      const stored = localStorage.getItem(CONFIG.storageKeys.offlineQueue);
      if (stored) {
        this.offlineQueue = JSON.parse(stored);
        // Retry any pending batches
        this.retryOfflineQueue();
      }
    } catch {
      this.offlineQueue = [];
    }
  }

  private saveOfflineQueue(): void {
    if (typeof localStorage === 'undefined') return;

    try {
      localStorage.setItem(
        CONFIG.storageKeys.offlineQueue,
        JSON.stringify(this.offlineQueue)
      );
    } catch {
      // Storage full or unavailable
    }
  }

  // ---------------------------------------------------------------------------
  // Property Sanitization
  // ---------------------------------------------------------------------------

  private sanitizeProperties(
    properties: Record<string, unknown>
  ): Record<string, unknown> {
    const blocked = new Set([
      'password',
      'token',
      'secret',
      'api_key',
      'scenario_text',
      'raw_scenario',
      'user_input',
    ]);

    const sanitized: Record<string, unknown> = {};

    for (const [key, value] of Object.entries(properties)) {
      if (blocked.has(key.toLowerCase())) continue;

      // Limit string length
      if (typeof value === 'string' && value.length > 500) {
        sanitized[key] = value.substring(0, 500) + '...';
      } else if (typeof value === 'object' && value !== null) {
        // Shallow sanitize nested objects
        sanitized[key] = JSON.stringify(value).substring(0, 500);
      } else {
        sanitized[key] = value;
      }
    }

    return sanitized;
  }
}

// -----------------------------------------------------------------------------
// Singleton Export
// -----------------------------------------------------------------------------

const analytics = new AnalyticsTracker();

// Auto-initialize on client side
if (typeof window !== 'undefined') {
  analytics.init().catch(console.error);
}

export default analytics;

// Named exports for convenience
export const {
  track,
  trackPageView,
  trackError,
  trackAnalysisSubmitted,
  trackVisualizationInteracted,
  trackSliderAdjusted,
  trackExplanationExpanded,
  trackExplanationCollapsed,
  trackRefinementTriggered,
  trackExport,
  setAnalysisId,
  getUserId,
  getSessionId,
  flush,
} = {
  track: analytics.track.bind(analytics),
  trackPageView: analytics.trackPageView.bind(analytics),
  trackError: analytics.trackError.bind(analytics),
  trackAnalysisSubmitted: analytics.trackAnalysisSubmitted.bind(analytics),
  trackVisualizationInteracted: analytics.trackVisualizationInteracted.bind(analytics),
  trackSliderAdjusted: analytics.trackSliderAdjusted.bind(analytics),
  trackExplanationExpanded: analytics.trackExplanationExpanded.bind(analytics),
  trackExplanationCollapsed: analytics.trackExplanationCollapsed.bind(analytics),
  trackRefinementTriggered: analytics.trackRefinementTriggered.bind(analytics),
  trackExport: analytics.trackExport.bind(analytics),
  setAnalysisId: analytics.setAnalysisId.bind(analytics),
  getUserId: analytics.getUserId.bind(analytics),
  getSessionId: analytics.getSessionId.bind(analytics),
  flush: analytics.flush.bind(analytics),
};
