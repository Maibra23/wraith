"use client";

import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import { CheckCircle2 } from "lucide-react";

interface RecommendationCardProps {
  recommendation: string;
  outcome: string;
  confidence: number;
  isVerified: boolean;
  className?: string;
}

export function RecommendationCard({
  recommendation,
  outcome,
  confidence,
  isVerified,
  className,
}: RecommendationCardProps) {
  const confidencePct = Math.round(confidence * 100);

  return (
    <GlassCard className={cn("p-6 space-y-4", className)}>
      <div className="flex items-start justify-between gap-3">
        <h2 className="text-lg font-semibold text-foreground">Recommendation</h2>
        {isVerified && (
          <span className="inline-flex items-center gap-1.5 rounded-md border border-success/50 bg-success/10 px-2 py-0.5 text-xs font-medium text-success">
            <CheckCircle2 className="h-3.5 w-3.5" />
            Verified
          </span>
        )}
      </div>
      <p className="text-base sm:text-lg font-medium text-foreground leading-snug">
        {recommendation}
      </p>
      <div>
        <p className="text-xs font-medium text-foreground-muted uppercase tracking-wider mb-1">
          Expected outcome
        </p>
        <p className="text-sm text-foreground">{outcome}</p>
      </div>
      <div>
        <div className="flex justify-between text-xs text-foreground-muted mb-1">
          <span>Confidence</span>
          <span>{confidencePct}%</span>
        </div>
        <div className="h-2 w-full rounded-full bg-background-elevated overflow-hidden">
          <div
            className="h-full rounded-full bg-primary transition-all duration-300"
            style={{ width: `${confidencePct}%` }}
          />
        </div>
      </div>
    </GlassCard>
  );
}
