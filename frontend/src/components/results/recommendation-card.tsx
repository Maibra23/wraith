"use client";

import { motion } from "framer-motion";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import { CheckCircle2, AlertTriangle, MinusCircle } from "lucide-react";
import type { EquilibriumResult, VerificationStatus } from "@/types/analysis";

interface RecommendationCardProps {
  recommendation: string;
  outcome: string;
  confidence: number;
  isVerified: boolean;
  verificationStatus?: VerificationStatus;
  verificationScope?: string;
  equilibrium?: EquilibriumResult | null;
  className?: string;
}

/** Parse expected_outcome when it looks like "Expected payoffs: {'p1': 4.0, 'p2': 4.0}" (Python-style) */
function formatExpectedOutcome(outcome: string): React.ReactNode {
  const match = outcome.match(/Expected payoffs:\s*\{([^}]+)\}/i);
  if (match) {
    try {
      const inner = match[1].replace(/'/g, '"').trim();
      const parsed = JSON.parse(`{${inner}}`) as Record<string, number>;
      const entries = Object.entries(parsed);
      if (entries.length === 0) return outcome;
      return (
        <span className="inline-flex flex-wrap gap-x-4 gap-y-1 items-baseline">
          {entries.map(([k, v], i) => (
            <span key={k}>
              {i > 0 && <span className="text-foreground-muted/50 mr-2">, </span>}
              <span className="text-foreground-muted">{k}: </span>
              <span className="font-medium tabular-nums text-foreground">{v}</span>
            </span>
          ))}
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

  const allSameStrategy =
    eq.type === "shapley_value" ||
    (entries.length > 1 &&
      entries.every(([, a]) => a === entries[0][1]));

  if (allSameStrategy && entries.length > 1) {
    const strategy = entries[0][1];
    return (
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className="rounded-md border border-primary/30 bg-primary/5 px-2 py-0.5 font-medium text-primary">
          {strategy}
        </span>
        {Object.keys(payoffs).length > 0 && (
          <span className="text-foreground-muted text-xs">
            →
          </span>
        )}
        {Object.entries(payoffs).map(([player, value]) => (
          <span
            key={player}
            className="inline-flex items-baseline gap-1 rounded-md border border-zinc-700/50 bg-zinc-800/50 px-2 py-0.5"
          >
            <span className="text-foreground-muted text-xs">{player}</span>
            <span className="tabular-nums text-foreground">{value}</span>
          </span>
        ))}
        {eq.type && (
          <span className="rounded-md border border-zinc-700/50 bg-zinc-800/50 px-2 py-0.5 text-xs text-foreground-muted capitalize">
            {eq.type.replace(/_/g, " ")}
          </span>
        )}
      </div>
    );
  }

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

function VerificationBadge({ status, scope }: { status?: VerificationStatus; scope?: string }) {
  if (status === "verified") {
    return (
      <motion.span
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.3, delay: 0.2 }}
        className="inline-flex items-center gap-1.5 rounded-md border border-success/50 bg-success/10 px-2 py-0.5 text-xs font-medium text-success"
        title={scope ? `Scope: ${scope.replace(/_/g, " ")}` : undefined}
      >
        <CheckCircle2 className="h-3.5 w-3.5" />
        Verified
      </motion.span>
    );
  }
  if (status === "failed") {
    return (
      <motion.span
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.3, delay: 0.2 }}
        className="inline-flex items-center gap-1.5 rounded-md border border-destructive/50 bg-destructive/10 px-2 py-0.5 text-xs font-medium text-destructive"
      >
        <AlertTriangle className="h-3.5 w-3.5" />
        Failed
      </motion.span>
    );
  }
  if (status === "skipped") {
    return (
      <motion.span
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.3, delay: 0.2 }}
        className="inline-flex items-center gap-1.5 rounded-md border border-zinc-500/50 bg-zinc-500/10 px-2 py-0.5 text-xs font-medium text-foreground-muted"
      >
        <MinusCircle className="h-3.5 w-3.5" />
        Not verified
      </motion.span>
    );
  }
  return null;
}

export function RecommendationCard({
  recommendation,
  outcome,
  confidence,
  isVerified,
  verificationStatus,
  verificationScope,
  equilibrium,
  className,
}: RecommendationCardProps) {
  const confidencePct = Math.round(confidence * 100);
  // Use 3-state status if available, fall back to boolean
  const effectiveStatus = verificationStatus ?? (isVerified ? "verified" : undefined);

  return (
    <GlassCard className={cn("p-6 space-y-5", className)}>
      <div className="flex items-start justify-between gap-3">
        <h2 className="text-lg font-semibold text-foreground">Recommendation</h2>
        <VerificationBadge status={effectiveStatus} scope={verificationScope} />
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
          <motion.div
            initial={{ width: 0 }}
            animate={{ width: `${confidencePct}%` }}
            transition={{ duration: 0.8, ease: "easeOut", delay: 0.4 }}
            className="h-full rounded-full bg-gradient-to-r from-primary to-blue-400"
          />
        </div>
      </div>
    </GlassCard>
  );
}
