"use client";

import { motion } from "framer-motion";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { CheckCircle2, AlertTriangle, MinusCircle, ShieldCheck, Info, ChartBar } from "lucide-react";
import type { EquilibriumResult, VerificationStatus } from "@/types/analysis";
import { formatDisplayNumber } from "@/lib/format-display-number";
import { Button } from "@/components/ui/button";

interface RecommendationCardProps {
  recommendation: string;
  outcome: string;
  confidence: number;
  isVerified: boolean;
  verificationStatus?: VerificationStatus;
  verificationScope?: string;
  equilibrium?: EquilibriumResult | null;
  /** Optional caveats from explanation to show risk context */
  caveats?: string;
  className?: string;
  /** Show "See in chart" button that scrolls to visualizations */
  showVizLink?: boolean;
  /** Optional map from player id to display name (e.g. player_1 -> Alice) for recommendation labels */
  playerLabels?: Record<string, string>;
  /** Called when user hovers the card so the matrix can pulse the equilibrium cell */
  onEquilibriumHover?: (equilibrium: EquilibriumResult | null) => void;
}

/* ------------------------------------------------------------------ */
/*  Confidence band helpers                                            */
/* ------------------------------------------------------------------ */

type ConfidenceBand = "high" | "moderate" | "low";

function getConfidenceBand(confidence: number): ConfidenceBand {
  const pct = confidence * 100;
  if (pct >= 80) return "high";
  if (pct >= 60) return "moderate";
  return "low";
}

const BAND_CONFIG: Record<ConfidenceBand, {
  label: string;
  color: string;
  barColor: string;
  explanation: string;
}> = {
  high: {
    label: "High confidence",
    color: "text-emerald-400",
    barColor: "bg-gradient-to-r from-emerald-500 to-emerald-400",
    explanation: "The game structure is clear and unambiguous.",
  },
  moderate: {
    label: "Moderate confidence",
    color: "text-amber-400",
    barColor: "bg-gradient-to-r from-amber-500 to-amber-400",
    explanation: "Multiple interpretations could fit; we chose the best match.",
  },
  low: {
    label: "Low confidence",
    color: "text-rose-400",
    barColor: "bg-gradient-to-r from-rose-500 to-rose-400",
    explanation: "The scenario is ambiguous; consider rephrasing.",
  },
};

/* ------------------------------------------------------------------ */
/*  Player name formatting                                              */
/* ------------------------------------------------------------------ */

function formatPlayerName(key: string, playerLabels?: Record<string, string>): string {
  if (playerLabels && playerLabels[key] !== undefined) return playerLabels[key];
  if (key.match(/^p\d+$/i)) {
    return `Player ${key.slice(1)}`;
  }
  if (key.match(/^player_?\d+$/i)) {
    return key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  }
  return key.charAt(0).toUpperCase() + key.slice(1);
}

/* ------------------------------------------------------------------ */
/*  Expected outcome formatting                                        */
/* ------------------------------------------------------------------ */

/** Parse expected_outcome when it looks like "Expected payoffs: {'p1': 4.0, 'p2': 4.0}" (Python-style) */
function formatExpectedOutcome(outcome: string, playerLabels?: Record<string, string>): React.ReactNode {
  const match = outcome.match(/Expected payoffs:\s*\{([^}]+)\}/i);
  if (match) {
    try {
      const inner = match[1].replace(/'/g, '"').trim();
      const parsed = JSON.parse(`{${inner}}`) as Record<string, number>;
      const entries = Object.entries(parsed);
      if (entries.length === 0) return outcome;

      // Find max payoff for relative framing
      const values = entries.map(([, v]) => v);
      const maxVal = Math.max(...values);
      const minVal = Math.min(...values);
      const allEqual = maxVal === minVal;

      return (
        <div className="space-y-2">
          <div className="flex flex-wrap gap-2">
            {entries.map(([k, v]) => (
              <span
                key={k}
                className="inline-flex items-baseline gap-1.5 rounded-md border border-zinc-700/50 bg-zinc-800/50 px-2.5 py-1"
              >
                <span className="text-foreground-muted text-xs">{formatPlayerName(k, playerLabels)}</span>
                <span className="font-semibold tabular-nums text-foreground">{formatDisplayNumber(v)}</span>
              </span>
            ))}
          </div>
          {entries.length === 2 && !allEqual && (
            <p className="text-xs text-foreground-muted">
              {formatPlayerName(entries.find(([, v]) => v === maxVal)?.[0] ?? "", playerLabels)} comes out ahead by{" "}
              <span className="font-medium text-foreground tabular-nums">{formatDisplayNumber(maxVal - minVal)}</span>
            </p>
          )}
        </div>
      );
    } catch {
      return <span className="text-sm text-foreground">{outcome}</span>;
    }
  }
  // Try to format any numbers in the raw outcome string
  const formattedOutcome = outcome.replace(/\b(\d{4,}(?:\.\d+)?)\b/g, (match) => {
    const num = parseFloat(match);
    return isNaN(num) ? match : formatDisplayNumber(num);
  });
  return <span className="text-sm text-foreground">{formattedOutcome}</span>;
}

/* ------------------------------------------------------------------ */
/*  Equilibrium display                                                */
/* ------------------------------------------------------------------ */

function EquilibriumRow({ eq, playerLabels }: { eq: EquilibriumResult; playerLabels?: Record<string, string> }) {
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
            <span className="text-foreground-muted text-xs">{formatPlayerName(player, playerLabels)}</span>
            <span className="tabular-nums text-foreground">{formatDisplayNumber(value)}</span>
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
            <span className="text-foreground-muted text-xs">{formatPlayerName(player, playerLabels)}</span>
            <span className="font-medium text-primary">{action}</span>
            {payoff != null && (
              <span className="text-foreground tabular-nums">→ {formatDisplayNumber(payoff)}</span>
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

/* ------------------------------------------------------------------ */
/*  Verification badge                                                 */
/* ------------------------------------------------------------------ */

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

/* ------------------------------------------------------------------ */
/*  Extract first sentence as the quick-scan strategy name             */
/* ------------------------------------------------------------------ */

function extractStrategyName(recommendation: string): string | null {
  // Try to extract the first short imperative phrase (up to ~60 chars)
  const firstSentence = recommendation.split(/[.!]\s/)[0];
  if (firstSentence && firstSentence.length <= 80 && firstSentence !== recommendation) {
    return firstSentence.replace(/\.$/, "");
  }
  return null;
}

/* ------------------------------------------------------------------ */
/*  Main component                                                     */
/* ------------------------------------------------------------------ */

export function RecommendationCard({
  recommendation,
  outcome,
  confidence,
  isVerified,
  verificationStatus,
  verificationScope,
  equilibrium,
  caveats,
  className,
  showVizLink = true,
  playerLabels,
  onEquilibriumHover,
}: RecommendationCardProps) {
  const confidencePct = Math.round(confidence * 100);
  const band = getConfidenceBand(confidence);
  const bandCfg = BAND_CONFIG[band];
  const effectiveStatus = verificationStatus ?? (isVerified ? "verified" : undefined);

  const strategyName = extractStrategyName(recommendation);
  const remainingText = strategyName
    ? recommendation.slice(strategyName.length).replace(/^[.!]\s*/, "")
    : recommendation;

  // Extract first caveat sentence as risk context
  const riskNote = caveats
    ? caveats.split(/\n/)[0]?.replace(/^[-*]\s*/, "").trim()
    : null;

  return (
    <div
      onMouseEnter={() => onEquilibriumHover?.(equilibrium ?? null)}
      onMouseLeave={() => onEquilibriumHover?.(null)}
    >
    <GlassCard className={cn("p-6 space-y-5", className)}>
      {/* Header: status on left, verification on right (no empty upper-left) */}
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-foreground-muted">
          <ShieldCheck className="h-4 w-4 text-primary/70 shrink-0" aria-hidden />
          <span className="text-xs font-medium uppercase tracking-wider">Status</span>
        </div>
        <VerificationBadge status={effectiveStatus} scope={verificationScope} />
      </div>

      {/* Quick-scan strategy header (3e) — restrained on mobile to avoid dominating viewport */}
      {strategyName && (
        <div className="rounded-lg bg-primary/5 border border-primary/20 px-3 sm:px-4 py-2.5 sm:py-3 max-w-full min-w-0">
          <p className="text-sm sm:text-base font-bold text-primary leading-snug break-words max-w-full">
            {strategyName}
          </p>
        </div>
      )}

      {/* Rationale (3a) — the recommendation text */}
      {remainingText && (
        <div>
          <p className="text-xs font-medium text-foreground-muted uppercase tracking-wider mb-1.5">
            Rationale
          </p>
          <p className="text-sm text-foreground leading-relaxed">
            {remainingText}
          </p>
        </div>
      )}

      {/* Equilibrium as inline context (3b) */}
      {equilibrium && (
        <div>
          <p className="text-xs font-medium text-foreground-muted uppercase tracking-wider mb-1.5">
            Equilibrium
          </p>
          <EquilibriumRow eq={equilibrium} playerLabels={playerLabels} />
        </div>
      )}

      {/* Expected outcome with player payoff badges (3c) */}
      <div>
        <p className="text-xs font-medium text-foreground-muted uppercase tracking-wider mb-1.5">
          Expected outcome
        </p>
        {formatExpectedOutcome(outcome, playerLabels)}
      </div>

      {/* Risk note (3a — "when this breaks down") */}
      {riskNote && riskNote.length > 10 && (
        <div className="rounded-md bg-amber-500/5 border border-amber-500/15 px-3 py-2.5">
          <p className="text-xs font-medium text-amber-400 uppercase tracking-wider mb-1">
            Risk consideration
          </p>
          <p className="text-xs text-foreground-muted leading-relaxed">
            {riskNote}
          </p>
        </div>
      )}

      {/* Confidence band (4a) — semantic label with subtle bar; whole block has explanatory tooltip */}
      <TooltipProvider>
        <Tooltip>
          <TooltipTrigger asChild>
            <div className="pt-1 max-w-full cursor-help">
              <div className="flex justify-between items-center text-foreground-muted mb-2">
                <div className="flex items-center gap-2 min-w-0">
                  <span className={cn("text-sm font-medium shrink-0", bandCfg.color)}>
                    {bandCfg.label}
                  </span>
                  <Info className="h-3.5 w-3.5 text-foreground-muted/60 shrink-0" aria-hidden />
                </div>
              </div>
              <div className="h-1.5 w-full max-w-full sm:max-w-[280px] rounded-full bg-background-elevated overflow-hidden">
                <motion.div
                  initial={{ width: 0 }}
                  animate={{ width: `${confidencePct}%` }}
                  transition={{ duration: 0.8, ease: "easeOut", delay: 0.4 }}
                  className={cn("h-full rounded-full", bandCfg.barColor)}
                />
              </div>
            </div>
          </TooltipTrigger>
          <TooltipContent side="top" className="max-w-xs">
            <p className="text-xs">
              <span className="font-medium">{confidencePct}%</span> — {bandCfg.explanation}
            </p>
          </TooltipContent>
        </Tooltip>
      </TooltipProvider>

      {/* See in chart link */}
      {showVizLink && (
        <div className="pt-2 border-t border-zinc-800/30">
          <Button
            variant="ghost"
            size="sm"
            className="text-xs text-foreground-muted hover:text-primary"
            onClick={() => {
              const vizSection = document.getElementById("section-visualizations");
              if (vizSection) {
                vizSection.scrollIntoView({ behavior: "smooth", block: "start" });
                // Add a brief highlight effect
                vizSection.classList.add("ring-2", "ring-primary/50", "ring-offset-2", "ring-offset-background");
                setTimeout(() => {
                  vizSection.classList.remove("ring-2", "ring-primary/50", "ring-offset-2", "ring-offset-background");
                }, 2000);
              }
            }}
          >
            <ChartBar className="h-3.5 w-3.5 mr-1.5" />
            See in chart
          </Button>
        </div>
      )}
    </GlassCard>
    </div>
  );
}
