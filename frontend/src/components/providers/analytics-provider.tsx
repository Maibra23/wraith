'use client';

// =============================================================================
// Wraith Analytics Provider
// =============================================================================
// React context provider for analytics tracking
// =============================================================================

import { createContext, useContext, useEffect, useState, ReactNode } from 'react';
import analytics from '@/lib/analytics';

interface AnalyticsContextValue {
  userId: string | null;
  sessionId: string | null;
  isInitialized: boolean;
  setAnalysisId: (id: string | null) => void;
}

const AnalyticsContext = createContext<AnalyticsContextValue>({
  userId: null,
  sessionId: null,
  isInitialized: false,
  setAnalysisId: () => {},
});

export function useAnalytics(): AnalyticsContextValue {
  return useContext(AnalyticsContext);
}

interface AnalyticsProviderProps {
  children: ReactNode;
}

export function AnalyticsProvider({ children }: AnalyticsProviderProps) {
  const [isInitialized, setIsInitialized] = useState(false);
  const [userId, setUserId] = useState<string | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(null);

  useEffect(() => {
    // Initialize analytics
    analytics.init().then(() => {
      setUserId(analytics.getUserId());
      setSessionId(analytics.getSessionId());
      setIsInitialized(true);
    });

    // Cleanup on unmount
    return () => {
      analytics.flush();
    };
  }, []);

  const setAnalysisId = (id: string | null) => {
    analytics.setAnalysisId(id);
  };

  return (
    <AnalyticsContext.Provider
      value={{
        userId,
        sessionId,
        isInitialized,
        setAnalysisId,
      }}
    >
      {children}
    </AnalyticsContext.Provider>
  );
}
