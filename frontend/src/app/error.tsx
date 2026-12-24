"use client";

import { ErrorFallback } from "@/components/error-fallback";
import { Header } from "@/components/layout/header";

export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="min-h-screen bg-background board-grid flex flex-col">
      <Header />
      <main className="flex-1 flex items-center justify-center p-6">
        <ErrorFallback
          message={error.message || "Something went wrong. Please try again."}
          onRetry={reset}
        />
      </main>
    </div>
  );
}
