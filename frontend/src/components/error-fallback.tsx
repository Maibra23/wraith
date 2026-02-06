"use client";

import Link from "next/link";
import { Button } from "@/components/ui/button";

interface ErrorFallbackProps {
  message?: string;
  onRetry?: () => void;
}

export function ErrorFallback({ message, onRetry }: ErrorFallbackProps) {
  return (
    <div className="min-h-[200px] flex flex-col items-center justify-center gap-4 p-6 text-center">
      <p className="text-foreground-muted">
        {message ?? "Something went wrong. Please try again."}
      </p>
      <div className="flex flex-wrap items-center justify-center gap-3">
        {onRetry && (
          <Button onClick={onRetry} variant="default">
            Try again
          </Button>
        )}
        <Button variant="outline" asChild>
          <Link href="/">Go home</Link>
        </Button>
      </div>
    </div>
  );
}
