"use client";

import { motion } from "framer-motion";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import { PRINT_COLORS } from "@/lib/export/print-styles";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { CheckCircle2, AlertTriangle, Info, ChartBar, Sparkles } from "lucide-react";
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
  /** "llm_fallback" when the AI estimated the answer instead of an exact solver */
  solverType?: string;
  /** Why the exact solver could not answer */
  solverNote?: string | null;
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
  /** When true, use print-optimized (white background) styling. */
  printMode?: boolean;
  /** Other stable outcomes the solver found, best first */
  otherEquilibria?: EquilibriumResult[];
  /** Why the recommended outcome is stable, in plain words */
  equilibriumNote?: string | null;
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
/*  Split pattern (legacy/cached "Split: {'player_1': 115.0, ...}" )    */
/* ------------------------------------------------------------------ */

function parseSplitRecommendation(
  text: string,
  playerLabels?: Record<string, string>,
  printMode?: boolean
): React.ReactNode | null {
  const match = text.match(/Split:\s*\{([^}]+)\}/i);
  if (!match) return null;
  try {
    const inner = match[1].replace(/'/g, '"').trim();
    const parsed = JSON.parse(`{${inner}}`) as Record<string, number>;
    const entries = Object.entries(parsed);
    if (entries.length === 0) return null;
    const badgeStyle = printMode ? { borderColor: PRINT_COLORS.border, backgroundColor: "#f3f4f6", color: PRINT_COLORS.text.primary } : undefined;
    const mutedStyle = printMode ? { color: PRINT_COLORS.text.muted } : undefined;
    return (
      <div className="flex flex-wrap gap-2">
        {entries.map(([k, v]) => (
          <span
            key={k}
            className={cn("inline-flex items-baseline gap-1.5 rounded-md border px-2.5 py-1", !printMode && "border-zinc-700/50 bg-zinc-800/50")}
            style={badgeStyle}
          >
            <span className={cn("text-xs", !printMode && "text-foreground-muted")} style={mutedStyle}>{formatPlayerName(k, playerLabels)}</span>
            <span className="font-semibold tabular-nums" style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{formatDisplayNumber(v)}</span>
          </span>
        ))}
      </div>
    );
  } catch {
    return null;
  }
}

/* ------------------------------------------------------------------ */
/*  Expected outcome formatting                                        */
/* ------------------------------------------------------------------ */

/** Parse expected_outcome: "Total surplus: X, Deal reached: Y" (backend legacy) or "Expected payoffs: {...}" */
function formatExpectedOutcome(
  outcome: string,
  playerLabels?: Record<string, string>,
  equilibrium?: EquilibriumResult | null,
  printMode?: boolean
): React.ReactNode {
  const badgeStyle = printMode ? { borderColor: PRINT_COLORS.border, backgroundColor: "#f3f4f6", color: PRINT_COLORS.text.primary } : undefined;
  const mutedStyle = printMode ? { color: PRINT_COLORS.text.muted } : undefined;
  const surplusMatch = outcome.match(/Total surplus:\s*([\d.]+),\s*Deal reached:\s*(True|False)/i);
  if (surplusMatch) {
    const surplus = parseFloat(surplusMatch[1]);
    const dealReached = surplusMatch[2].toLowerCase() === "true";
    const surplusStr = formatDisplayNumber(surplus);
    return (
      <div className="space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={cn(
              "inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium",
              !printMode && (dealReached ? "border-success/50 bg-success/10 text-success" : "border-amber-500/50 bg-amber-500/10 text-amber-400")
            )}
            style={printMode ? { borderColor: dealReached ? PRINT_COLORS.accent.success : PRINT_COLORS.accent.warning, backgroundColor: dealReached ? "#d1fae5" : "#fef3c7", color: dealReached ? PRINT_COLORS.accent.success : PRINT_COLORS.accent.warning } : undefined}
          >
            {dealReached ? "Deal reached" : "No deal"}
          </span>
          {dealReached && (
            <span className={cn("text-xs", !printMode && "text-foreground-muted")} style={mutedStyle}>
              Total value created: <span className="font-medium tabular-nums" style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{surplusStr}</span>
            </span>
          )}
        </div>
        {dealReached && equilibrium?.payoffs && Object.keys(equilibrium.payoffs).length > 0 && (
          <div className="flex flex-wrap gap-2">
            {Object.entries(equilibrium.payoffs).map(([k, v]) => (
              <span
                key={k}
                className={cn("inline-flex items-baseline gap-1.5 rounded-md border px-2.5 py-1", !printMode && "border-zinc-700/50 bg-zinc-800/50")}
                style={badgeStyle}
              >
                <span className={cn("text-xs", !printMode && "text-foreground-muted")} style={mutedStyle}>{formatPlayerName(k, playerLabels)}</span>
                <span className="font-semibold tabular-nums" style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{formatDisplayNumber(v)}</span>
              </span>
            ))}
          </div>
        )}
      </div>
    );
  }

  const match = outcome.match(/Expected payoffs:\s*\{([^}]+)\}/i);
  if (match) {
    try {
      const inner = match[1].replace(/'/g, '"').trim();
      const parsed = JSON.parse(`{${inner}}`) as Record<string, number>;
      const entries = Object.entries(parsed);
      if (entries.length === 0) return outcome;

      return (
        <div className="space-y-2">
          <div className="flex flex-wrap gap-2">
            {entries.map(([k, v]) => (
              <span
                key={k}
                className={cn("inline-flex items-baseline gap-1.5 rounded-md border px-2.5 py-1", !printMode && "border-zinc-700/50 bg-zinc-800/50")}
                style={badgeStyle}
              >
                <span className={cn("text-xs", !printMode && "text-foreground-muted")} style={mutedStyle}>{formatPlayerName(k, playerLabels)}</span>
                <span className="font-semibold tabular-nums" style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{formatDisplayNumber(v)}</span>
              </span>
            ))}
          </div>
        </div>
      );
    } catch {
      return <span className="text-sm text-foreground" style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{outcome}</span>;
    }
  }
  const formattedOutcome = outcome.replace(/\b(\d{4,}(?:\.\d+)?)\b/g, (match) => {
    const num = parseFloat(match);
    return isNaN(num) ? match : formatDisplayNumber(num);
  });
  return <span className="text-sm text-foreground" style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{formattedOutcome}</span>;
}

/* ------------------------------------------------------------------ */
/*  Equilibrium display                                                */
/* ------------------------------------------------------------------ */

function EquilibriumRow({ eq, playerLabels, printMode }: { eq: EquilibriumResult; playerLabels?: Record<string, string>; printMode?: boolean }) {
  const entries = Object.entries(eq.strategies ?? {});
  const payoffs = eq.payoffs ?? {};
  const primaryStyle = printMode ? { borderColor: "#bfdbfe", backgroundColor: "#eff6ff", color: PRINT_COLORS.accent.primary } : undefined;
  const neutralStyle = printMode ? { borderColor: PRINT_COLORS.border, backgroundColor: "#f3f4f6", color: PRINT_COLORS.text.muted } : undefined;

  if (entries.length === 0) return null;

  const allSameStrategy =
    eq.type === "shapley_value" ||
    (entries.length > 1 &&
      entries.every(([, a]) => a === entries[0][1]));

  if (allSameStrategy && entries.length > 1) {
    const strategy = entries[0][1];
    return (
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className={cn("rounded-md border px-2 py-0.5 font-medium", !printMode && "border-primary/30 bg-primary/5 text-primary")} style={primaryStyle}>
          {strategy}
        </span>
        {Object.keys(payoffs).length > 0 && (
          <span className={cn("text-xs", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
            →
          </span>
        )}
        {Object.entries(payoffs).map(([player, value]) => (
          <span
            key={player}
            className={cn("inline-flex items-baseline gap-1 rounded-md border px-2 py-0.5", !printMode && "border-zinc-700/50 bg-zinc-800/50")}
            style={neutralStyle}
          >
            <span className={cn("text-xs", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>{formatPlayerName(player, playerLabels)}</span>
            <span className="tabular-nums" style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{formatDisplayNumber(value)}</span>
          </span>
        ))}
        {eq.type && (
          <span className={cn("rounded-md border px-2 py-0.5 text-xs capitalize", !printMode && "border-zinc-700/50 bg-zinc-800/50 text-foreground-muted")} style={neutralStyle}>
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
            className={cn("inline-flex items-baseline gap-1 rounded-md border px-2 py-0.5", !printMode && "border-primary/30 bg-primary/5")}
            style={primaryStyle}
          >
            <span className={cn("text-xs", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>{formatPlayerName(player, playerLabels)}</span>
            <span className={cn("font-medium", !printMode && "text-primary")} style={printMode ? { color: PRINT_COLORS.accent.primary } : undefined}>{action}</span>
            {payoff != null && (
              <span className="tabular-nums" style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>→ {formatDisplayNumber(payoff)}</span>
            )}
          </span>
        );
      })}
      {eq.type && (
        <span className={cn("rounded-md border px-2 py-0.5 text-xs capitalize", !printMode && "border-zinc-700/50 bg-zinc-800/50 text-foreground-muted")} style={neutralStyle}>
          {eq.type.replace(/_/g, " ")}
        </span>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Other stable outcomes                                              */
/* ------------------------------------------------------------------ */

/** One line per outcome; group games are summarized by head count ("3 choose 'Go', 2 choose 'Stay'"). */
export function summarizeOutcome(eq: EquilibriumResult, playerLabels?: Record<string, string>): string {
  const entries = Object.entries(eq.strategies ?? {});
  if (entries.length >= 3) {
    const counts = new Map<string, number>();
    for (const [, a] of entries) counts.set(a, (counts.get(a) ?? 0) + 1);
    if (counts.size === 1) return `Everyone: ${entries[0][1]}`;
    return [...counts.entries()]
      .sort((a, b) => b[1] - a[1])
      .map(([a, c]) => `${c} choose '${a}'`)
      .join(", ");
  }
  return entries.map(([p, a]) => `${formatPlayerName(p, playerLabels)}: ${a}`).join(" · ");
}

function OtherOutcomes({
  outcomes,
  playerLabels,
  printMode,
}: {
  outcomes: EquilibriumResult[];
  playerLabels?: Record<string, string>;
  printMode?: boolean;
}) {
  // Group games list the same head count once ("2 choose 'Go'..." for every pair of people)
  const seen = new Map<string, number>();
  for (const eq of outcomes) {
    const line = summarizeOutcome(eq, playerLabels);
    seen.set(line, (seen.get(line) ?? 0) + 1);
  }
  const lines = [...seen.entries()].slice(0, 4);
  const muted = printMode ? { color: PRINT_COLORS.text.muted } : undefined;
  return (
    <div>
      <p className={cn("text-xs font-medium uppercase tracking-wider mb-1.5", !printMode && "text-foreground-muted")} style={muted}>
        Other stable outcomes
      </p>
      <ul className="space-y-1">
        {lines.map(([line, n]) => (
          <li key={line} className={cn("text-sm", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>
            {line}
            {n > 1 && (
              <span className={cn("ml-1 text-xs", !printMode && "text-foreground-muted")} style={muted}>
                ({n} ways, depending on who)
              </span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Verification badge                                                 */
/* ------------------------------------------------------------------ */

/** Trust badge: only show for verified or failed; hide for skipped/unknown to reduce clutter. */
function VerificationBadge({ status, scope, printMode }: { status?: VerificationStatus; scope?: string; printMode?: boolean }) {
  if (status === "verified") {
    return (
      <motion.span
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.3, delay: 0.2 }}
        className={cn("inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-medium", !printMode && "border-success/50 bg-success/10 text-success")}
        style={printMode ? { borderColor: PRINT_COLORS.accent.success, backgroundColor: "#d1fae5", color: PRINT_COLORS.accent.success } : undefined}
        title={
          "The answer was checked mathematically against the numbers in \"Check our reading\". " +
          "That checks the maths, not how your text was read, so glance at those numbers too." +
          (scope ? ` (Check: ${scope.replace(/_/g, " ")})` : "")
        }
      >
        <CheckCircle2 className="h-3.5 w-3.5" />
        Maths checked
      </motion.span>
    );
  }
  if (status === "failed") {
    return (
      <motion.span
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.3, delay: 0.2 }}
        className={cn("inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-medium", !printMode && "border-amber-500/50 bg-amber-500/10 text-amber-400")}
        style={printMode ? { borderColor: PRINT_COLORS.accent.warning, backgroundColor: "#fef3c7", color: PRINT_COLORS.accent.warning } : undefined}
      >
        <AlertTriangle className="h-3.5 w-3.5" />
        Review needed
      </motion.span>
    );
  }
  return null;
}

/** Shown instead of the verification badge when the AI, not an exact solver, produced the answer. */
function AiEstimateBadge({ note, printMode }: { note?: string | null; printMode?: boolean }) {
  return (
    <motion.span
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ duration: 0.3, delay: 0.2 }}
      className={cn("inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-medium", !printMode && "border-sky-500/50 bg-sky-500/10 text-sky-300")}
      style={printMode ? { borderColor: "#0284c7", backgroundColor: "#e0f2fe", color: "#0369a1" } : undefined}
      title={
        "Estimated by the AI, not computed by an exact solver, so it has not been checked mathematically." +
        (note ? ` Reason: ${note}` : "")
      }
      data-testid="ai-estimate-badge"
    >
      <Sparkles className="h-3.5 w-3.5" />
      AI estimate, not verified
    </motion.span>
  );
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

const BAND_BAR_COLORS_PRINT: Record<ConfidenceBand, string> = {
  high: PRINT_COLORS.accent.success,
  moderate: PRINT_COLORS.accent.warning,
  low: "#dc2626",
};

export function RecommendationCard({
  recommendation,
  outcome,
  confidence,
  isVerified,
  verificationStatus,
  verificationScope,
  solverType,
  solverNote,
  equilibrium,
  caveats,
  className,
  showVizLink = true,
  playerLabels,
  onEquilibriumHover,
  printMode = false,
  otherEquilibria,
  equilibriumNote,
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

  const cardContent = (
    <>
      {/* Trust indicator top-right: AI estimates are always labelled; otherwise only verified or failed */}
      {solverType === "llm_fallback" ? (
        <div className="flex justify-end">
          <AiEstimateBadge note={solverNote} printMode={printMode} />
        </div>
      ) : effectiveStatus === "verified" || effectiveStatus === "failed" ? (
        <div className="flex justify-end">
          <VerificationBadge status={effectiveStatus} scope={verificationScope} printMode={printMode} />
        </div>
      ) : null}

      {/* Quick-scan strategy header (3e) — restrained on mobile to avoid dominating viewport */}
      {strategyName && (
        <div
          className={cn("rounded-lg border px-3 sm:px-4 py-2.5 sm:py-3 max-w-full min-w-0", !printMode && "bg-primary/5 border-primary/20")}
          style={printMode ? { backgroundColor: "#eff6ff", borderColor: "#bfdbfe" } : undefined}
        >
          <p
            className={cn("text-sm sm:text-base font-bold leading-snug break-words max-w-full", !printMode && "text-primary")}
            style={printMode ? { color: PRINT_COLORS.accent.primary } : undefined}
          >
            {strategyName}
          </p>
        </div>
      )}

      {/* Rationale (3a) — the recommendation text; parse legacy "Split: {...}" as badges */}
      {remainingText && (() => {
        const splitBadges = parseSplitRecommendation(remainingText, playerLabels, printMode);
        if (splitBadges) {
          return (
            <div>
              <p className={cn("text-xs font-medium uppercase tracking-wider mb-1.5", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
                Recommended move
              </p>
              {splitBadges}
            </div>
          );
        }
        return (
          <div>
            <p className={cn("text-xs font-medium uppercase tracking-wider mb-1.5", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
              Recommended move
            </p>
            <p className={cn("text-sm leading-relaxed", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>
              {remainingText}
            </p>
          </div>
        );
      })()}

      {/* Equilibrium as inline context (3b); hide when only payoffs (bargaining) so Expected outcome carries the split */}
      {equilibrium && (equilibrium.strategies && Object.keys(equilibrium.strategies).length > 0) && (
        <div>
          <p className={cn("text-xs font-medium uppercase tracking-wider mb-1.5", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
            Equilibrium
          </p>
          <EquilibriumRow eq={equilibrium} playerLabels={playerLabels} printMode={printMode} />
          {equilibriumNote && (
            <p className={cn("mt-2 text-xs leading-relaxed", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
              {equilibriumNote}
            </p>
          )}
        </div>
      )}

      {/* Other stable outcomes (e.g. a different person volunteers, or the mixed version) */}
      {otherEquilibria && otherEquilibria.length > 0 && (
        <OtherOutcomes outcomes={otherEquilibria} playerLabels={playerLabels} printMode={printMode} />
      )}

      {/* Expected outcome with player payoff badges (3c) */}
      <div>
        <p className={cn("text-xs font-medium uppercase tracking-wider mb-1.5", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
          Expected outcome
        </p>
        {formatExpectedOutcome(outcome, playerLabels, equilibrium, printMode)}
      </div>

      {/* Risk note (3a — "when this breaks down") */}
      {riskNote && riskNote.length > 10 && (
        <div
          className={cn("rounded-md border px-3 py-2.5", !printMode && "bg-amber-500/5 border-amber-500/15")}
          style={printMode ? { backgroundColor: "#fef3c7", borderColor: PRINT_COLORS.accent.warning } : undefined}
        >
          <p className={cn("text-xs font-medium uppercase tracking-wider mb-1", !printMode && "text-amber-400")} style={printMode ? { color: PRINT_COLORS.accent.warning } : undefined}>
            Risk consideration
          </p>
          <p className={cn("text-xs leading-relaxed", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
            {riskNote}
          </p>
        </div>
      )}

      {/* Confidence band (4a) — semantic label with subtle bar; whole block has explanatory tooltip */}
      <TooltipProvider>
        <Tooltip>
          <TooltipTrigger asChild>
            <div className="pt-1 max-w-full cursor-help">
              <div className={cn("flex justify-between items-center mb-2", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
                <div className="flex items-center gap-2 min-w-0">
                  <span className={cn("text-sm font-medium shrink-0", !printMode && bandCfg.color)} style={printMode ? { color: BAND_BAR_COLORS_PRINT[band] } : undefined}>
                    {bandCfg.label}
                  </span>
                  <Info className={cn("h-3.5 w-3.5 shrink-0", !printMode && "text-foreground-muted/60")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined} aria-hidden />
                </div>
              </div>
              <div className={cn("h-1.5 w-full max-w-full sm:max-w-[280px] rounded-full overflow-hidden", !printMode && "bg-background-elevated")} style={printMode ? { backgroundColor: "#e5e7eb" } : undefined}>
                <motion.div
                  initial={{ width: 0 }}
                  animate={{ width: `${confidencePct}%` }}
                  transition={{ duration: 0.8, ease: "easeOut", delay: 0.4 }}
                  className={cn("h-full rounded-full", !printMode && bandCfg.barColor)}
                  style={printMode ? { backgroundColor: BAND_BAR_COLORS_PRINT[band] } : undefined}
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
      {showVizLink && !printMode && (
        <div className="pt-2 border-t border-zinc-800/30">
          <Button
            variant="ghost"
            size="sm"
            className="text-xs text-foreground-muted hover:text-primary"
            onClick={() => {
              const vizSection = document.getElementById("section-visualizations");
              if (vizSection) {
                vizSection.scrollIntoView({ behavior: "smooth", block: "start" });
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
    </>
  );

  return (
    <div
      onMouseEnter={() => onEquilibriumHover?.(equilibrium ?? null)}
      onMouseLeave={() => onEquilibriumHover?.(null)}
    >
      {printMode ? (
        <div
          className={cn("rounded-xl border p-6 space-y-5", className)}
          style={{ backgroundColor: "#f9fafb", borderColor: PRINT_COLORS.border }}
        >
          {cardContent}
        </div>
      ) : (
        <GlassCard className={cn("p-6 space-y-5", className)}>
          {cardContent}
        </GlassCard>
      )}
    </div>
  );
}
