// =============================================================================
// Wraith Analytics React Hooks
// =============================================================================
// React hooks for analytics integration in components
// =============================================================================

'use client';

import { useEffect, useRef, useCallback } from 'react';
import analytics, { EventCategory } from './analytics';

/**
 * Hook to track page views automatically
 */
export function usePageView(pageName?: string): void {
  useEffect(() => {
    analytics.trackPageView(pageName);
  }, [pageName]);
}

/**
 * Hook to track section dwell time (e.g., for explanation sections)
 */
export function useDwellTime(
  sectionName: string,
  isExpanded: boolean,
  onCollapse?: (dwellTimeMs: number) => void
): void {
  const expandedAtRef = useRef<number | null>(null);

  useEffect(() => {
    if (isExpanded) {
      expandedAtRef.current = Date.now();
      analytics.trackExplanationExpanded(sectionName);
    } else if (expandedAtRef.current !== null) {
      const dwellTime = Date.now() - expandedAtRef.current;
      analytics.trackExplanationCollapsed(sectionName, dwellTime);
      onCollapse?.(dwellTime);
      expandedAtRef.current = null;
    }
  }, [isExpanded, sectionName, onCollapse]);
}

/**
 * Hook to set analysis context
 */
export function useAnalyticsContext(analysisId: string | null | undefined): void {
  useEffect(() => {
    analytics.setAnalysisId(analysisId || null);
    return () => {
      analytics.setAnalysisId(null);
    };
  }, [analysisId]);
}

/**
 * Hook to track component visibility (intersection observer)
 */
export function useVisibilityTracking(
  category: EventCategory,
  eventName: string,
  properties?: Record<string, unknown>
): React.RefObject<HTMLDivElement> {
  const ref = useRef<HTMLDivElement>(null);
  const tracked = useRef(false);

  useEffect(() => {
    const element = ref.current;
    if (!element || tracked.current) return;

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting && !tracked.current) {
            analytics.track(category, eventName, properties || {});
            tracked.current = true;
            observer.disconnect();
          }
        });
      },
      { threshold: 0.5 }
    );

    observer.observe(element);

    return () => observer.disconnect();
  }, [category, eventName, properties]);

  return ref;
}

/**
 * Hook for tracking slider interactions with debouncing
 */
export function useSliderTracking(
  paramName: string,
  debounceMs: number = 500
): {
  onValueChange: (oldValue: number, newValue: number) => void;
} {
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lastValueRef = useRef<number | null>(null);

  const onValueChange = useCallback(
    (oldValue: number, newValue: number) => {
      // Clear existing timeout
      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current);
      }

      // Store the initial value
      if (lastValueRef.current === null) {
        lastValueRef.current = oldValue;
      }

      // Debounce the tracking
      timeoutRef.current = setTimeout(() => {
        if (lastValueRef.current !== null && lastValueRef.current !== newValue) {
          analytics.trackSliderAdjusted(paramName, lastValueRef.current, newValue);
        }
        lastValueRef.current = null;
      }, debounceMs);
    },
    [paramName, debounceMs]
  );

  return { onValueChange };
}

/**
 * Hook for tracking form submission
 */
export function useFormTracking(): {
  trackSubmit: (formName: string, data?: Record<string, unknown>) => void;
  trackError: (formName: string, error: string) => void;
} {
  const trackSubmit = useCallback(
    (formName: string, data?: Record<string, unknown>) => {
      analytics.track('input', `${formName}_submitted`, data || {});
    },
    []
  );

  const trackError = useCallback((formName: string, error: string) => {
    analytics.trackError('validation_error', error, { form: formName });
  }, []);

  return { trackSubmit, trackError };
}

/**
 * Hook to track visualization interactions
 */
export function useVisualizationTracking(vizType: string): {
  trackInteraction: (interactionType: string, data?: Record<string, unknown>) => void;
  trackTabChange: (fromTab: string, toTab: string) => void;
} {
  const trackInteraction = useCallback(
    (interactionType: string, data?: Record<string, unknown>) => {
      analytics.trackVisualizationInteracted(vizType, interactionType, data);
    },
    [vizType]
  );

  const trackTabChange = useCallback(
    (fromTab: string, toTab: string) => {
      analytics.track('visualization', 'visualization_tab_changed', {
        viz_type: vizType,
        from_type: fromTab,
        to_type: toTab,
      });
    },
    [vizType]
  );

  return { trackInteraction, trackTabChange };
}

/**
 * Hook for tracking refinement workflow
 */
export function useRefinementTracking(): {
  trackRefinement: (paramsChanged: string[], refinementNumber: number) => void;
  trackRefinementComplete: (durationMs: number, changesDetected: boolean) => void;
  trackHistoryRestore: (historyIndex: number) => void;
} {
  const trackRefinement = useCallback(
    (paramsChanged: string[], refinementNumber: number) => {
      analytics.trackRefinementTriggered(paramsChanged, refinementNumber);
    },
    []
  );

  const trackRefinementComplete = useCallback(
    (durationMs: number, changesDetected: boolean) => {
      analytics.track('what_if', 'refinement_completed', {
        duration_ms: durationMs,
        changes_detected: changesDetected,
      });
    },
    []
  );

  const trackHistoryRestore = useCallback((historyIndex: number) => {
    analytics.track('what_if', 'history_restored', {
      history_index: historyIndex,
    });
  }, []);

  return { trackRefinement, trackRefinementComplete, trackHistoryRestore };
}

/**
 * Hook for tracking export actions
 */
export function useExportTracking(): {
  trackExportInitiated: (format: string) => void;
  trackExportCompleted: (format: string, fileSize?: number) => void;
  trackShareLinkCopied: () => void;
} {
  const trackExportInitiated = useCallback((format: string) => {
    analytics.track('export', 'export_initiated', { format });
  }, []);

  const trackExportCompleted = useCallback(
    (format: string, fileSize?: number) => {
      analytics.trackExport(format, fileSize);
    },
    []
  );

  const trackShareLinkCopied = useCallback(() => {
    analytics.track('export', 'share_link_copied', {});
  }, []);

  return { trackExportInitiated, trackExportCompleted, trackShareLinkCopied };
}
