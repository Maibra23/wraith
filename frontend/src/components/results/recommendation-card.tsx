"use client";

import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import { CheckCircle2 } from "lucide-react";
import type { EquilibriumResult } from "@/types/analysis";

interface RecommendationCardProps {
  recommendation: string;
  outcome: string;
  confidence: number;
  isVerified: boolean;
  equilibrium?: EquilibriumResult | null;
  className?: string;
}

function EquilibriumMini({ eq }: { eq: EquilibriumResult }) {
  const strategies = Object.entries(eq.strategies);
  const payoffs = eq.payoffs;

  if (strategies.length === 0) return null;

  return (
    <div className="flex flex-wrap gap-2 mt-3">
      {strategies.map(([player, action]) => {
        const payoff = payoffs[player];
        return (
          <div
            key={player}
            className="inline-flex items-center gap-1.5 rounded-md border border-primary/30 bg-primary/5 px-2.5 py-1"
          >
            <span className="text-[10px] text-foreground-muted">{player}</span>
            <span className="text-xs font-medium text-primary">{action}</span>
            {payoff != null && (
              <>
                <span className="text-[10px] text-foreground-muted">&rarr;</span>
                <span className="text-xs font-semibold text-foreground">
                  {payoff}
                </span>
              </>
            )}
          </div>
        );
      })}
      {eq.type && (
        <span className="inline-flex items-center rounded-md border border-zinc-700/50 bg-zinc-800/50 px-2 py-1 text-[10px] text-foreground-muted capitalize">
          {eq.type.replace(/_/g, " ")}
        </span>
      )}
    </div>
  );
}

export function RecommendationCard({
  recommendation,
  outcome,
  confidence,
  isVerified,
  equilibrium,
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

      {/* Inline equilibrium visual */}
      {equilibrium && <EquilibriumMini eq={equilibrium} />}

      <div>
        <p className="text-xs font-medium text-foreground-muted uppercase tracking-wider mb-1">
          Expected outcome
        </p>
        <p className="text-sm text-foreground">{outcome}</p>
      </div>
      <div>
        <div className="flex justify-between items-baseline text-foreground-muted mb-2">
          <span className="text-xs">Confidence</span>
          <span className="text-2xl font-bold text-foreground tabular-nums">{confidencePct}%</span>
        </div>
        <div className="h-4 w-full rounded-full bg-background-elevated overflow-hidden">
          <div
            className="h-full rounded-full bg-gradient-to-r from-primary to-blue-400 transition-all duration-700 ease-out"
            style={{ width: `${confidencePct}%` }}
          />
        </div>
      </div>
    </GlassCard>
  );
}
