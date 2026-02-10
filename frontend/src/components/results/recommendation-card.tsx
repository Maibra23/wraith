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

/** Parse expected_outcome when it looks like "Expected payoffs: {'p1': 4.0, 'p2': 4.0}" */
function formatExpectedOutcome(outcome: string): React.ReactNode {
  const match = outcome.match(/Expected payoffs:\s*\{([^}]+)\}/i);
  if (match) {
    try {
      const inner = match[1].replace(/'/g, '"').trim();
      const parsed = JSON.parse(`{${inner}}`) as Record<string, number>;
      const parts = Object.entries(parsed).map(([k, v]) => (
        <span key={k}>
          <span className="text-foreground-muted">{k}: </span>
          <span className="font-medium tabular-nums text-foreground">{v}</span>
        </span>
      ));
      return (
        <span className="inline-flex flex-wrap gap-x-4 gap-y-1">
          {parts.reduce<React.ReactNode[]>((acc, el, i) => {
            if (i > 0) acc.push(<span key={`sep-${i}`} className="text-foreground-muted/50">·</span>);
            acc.push(<span key={i}>{el}</span>);
            return acc;
          }, [])}
        </span>
      );
    } catch {
      return outcome;
    }
  }
  return outcome;
}

function EquilibriumRow({ eq }: { eq: EquilibriumResult }) {
  const entries = Object.entries(eq.strategies ?? {});
  const payoffs = eq.payoffs ?? {};

  if (entries.length === 0) return null;

  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      {entries.map(([player, action]) => {
        const payoff = payoffs[player];
        return (
          <span
            key={player}
            className="inline-flex items-baseline gap-1 rounded-md border border-primary/30 bg-primary/5 px-2 py-0.5"
          >
            <span className="text-foreground-muted text-xs">{player}</span>
            <span className="font-medium text-primary">{action}</span>
            {payoff != null && (
              <span className="text-foreground tabular-nums">→ {payoff}</span>
            )}
          </span>
        );
      })}
      {eq.type && (
        <span className="rounded-md border border-zinc-700/50 bg-zinc-800/50 px-2 py-0.5 text-xs text-foreground-muted capitalize">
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
    <GlassCard className={cn("p-6 space-y-5", className)}>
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

      {equilibrium && (
        <div>
          <p className="text-xs font-medium text-foreground-muted uppercase tracking-wider mb-1.5">
            Equilibrium
          </p>
          <EquilibriumRow eq={equilibrium} />
        </div>
      )}

      <div>
        <p className="text-xs font-medium text-foreground-muted uppercase tracking-wider mb-1.5">
          Expected outcome
        </p>
        <p className="text-sm text-foreground">
          {formatExpectedOutcome(outcome)}
        </p>
      </div>

      <div className="pt-1">
        <div className="flex justify-between items-baseline text-foreground-muted mb-2">
          <span className="text-xs">Confidence</span>
          <span className="text-xl font-bold text-foreground tabular-nums">
            {confidencePct}%
          </span>
        </div>
        <div className="h-2 w-full rounded-full bg-background-elevated overflow-hidden">
          <div
            className="h-full rounded-full bg-gradient-to-r from-primary to-blue-400 transition-all duration-700 ease-out"
            style={{ width: `${confidencePct}%` }}
          />
        </div>
      </div>
    </GlassCard>
  );
}
