"use client";

import { ErrorFallback } from "@/components/error-fallback";

export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="min-h-screen bg-background flex items-center justify-center p-6">
      <ErrorFallback
        message={error.message || "Something went wrong. Please try again."}
        onRetry={reset}
      />
    </div>
  );
}
