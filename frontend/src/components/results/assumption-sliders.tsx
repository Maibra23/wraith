"use client";

import * as React from "react";
import { GlassCard } from "@/components/ui/glass-card";
import { Slider } from "@/components/ui/slider";
import { Button } from "@/components/ui/button";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import { formatDisplayNumber } from "@/lib/format-display-number";
import { SlidersHorizontal, Info, RotateCcw, History } from "lucide-react";
import type { InteractiveParam, EquilibriumResult } from "@/types/analysis";

interface AssumptionSlidersProps {
  parameters: Record<string, InteractiveParam>;
  onRefine: (values: Record<string, number>) => void;
  isRefining: boolean;
  previousEquilibrium?: EquilibriumResult | null;
  currentEquilibrium?: EquilibriumResult | null;
  className?: string;
  /** Session ID for localStorage persistence */
  sessionId?: string;
}

/* ------------------------------------------------------------------ */
/*  Parameter tooltip descriptions                                     */
/* ------------------------------------------------------------------ */

const PARAM_DESCRIPTIONS: Record<string, string> = {
  payoff_scale: "Adjusts all values proportionally. Higher means bigger stakes, lower means smaller stakes.",
  discount_factor: "How much you value future outcomes compared to immediate ones. Lower values mean you prefer quick wins over long-term benefits.",
  risk_tolerance: "Your comfort with uncertainty. Lower means you prefer safe, predictable options. Higher means you're willing to take chances.",
  bargaining_power: "Your relative strength in the negotiation. Higher values give you more leverage when splitting the value.",
  cooperation_probability: "How likely the other party is to cooperate with you. This affects whether cooperating or competing is the better choice.",
};

function getParamDescription(paramKey: string, label: string): string | null {
  // Check exact match
  if (PARAM_DESCRIPTIONS[paramKey]) return PARAM_DESCRIPTIONS[paramKey];
  // Check suffix match (e.g., "outside_options.Player1" → look for "outside_options")
  const baseKey = paramKey.split(".")[0];
  if (PARAM_DESCRIPTIONS[baseKey]) return PARAM_DESCRIPTIONS[baseKey];
  // In an auction the same key holds the bidder's value, which only the label tells apart
  if (label.startsWith("What winning is worth")) {
    return "The value of the prize to this bidder. A higher value supports a higher bid.";
  }
  // Check if it contains "outside_option" or "batna"
  if (paramKey.toLowerCase().includes("outside") || paramKey.toLowerCase().includes("batna")) {
    return "Your backup option if no deal is reached. A better backup gives you more negotiating power.";
  }
  return null;
}

/* ------------------------------------------------------------------ */
/*  Preset scenarios                                                   */
/* ------------------------------------------------------------------ */

interface PresetScenario {
  label: string;
  description: string;
  getValues: (params: Record<string, InteractiveParam>) => Record<string, number>;
}

const PRESET_SCENARIOS: PresetScenario[] = [
  {
    label: "Conservative",
    description: "Low risk, cautious approach",
    getValues: (params) =>
      Object.fromEntries(
        Object.entries(params).map(([k, p]) => [k, p.min + (p.max - p.min) * 0.25])
      ),
  },
  {
    label: "Aggressive",
    description: "High risk, maximum leverage",
    getValues: (params) =>
      Object.fromEntries(
        Object.entries(params).map(([k, p]) => [k, p.min + (p.max - p.min) * 0.85])
      ),
  },
  {
    label: "Balanced",
    description: "Middle-ground defaults",
    getValues: (params) =>
      Object.fromEntries(
        Object.entries(params).map(([k, p]) => [k, p.min + (p.max - p.min) * 0.5])
      ),
  },
];

/* ------------------------------------------------------------------ */
/*  History entry type                                                 */
/* ------------------------------------------------------------------ */

interface HistoryEntry {
  values: Record<string, number>;
  strategy: string;
  timestamp: number;
}

/* ------------------------------------------------------------------ */
/*  PayoffDelta with summary banner                                    */
/* ------------------------------------------------------------------ */

function PayoffDelta({
  previous,
  current,
  paramChanges,
}: {
  previous: EquilibriumResult;
  current: EquilibriumResult;
  paramChanges?: { key: string; from: number; to: number; label: string }[];
}) {
  // Only players with a payoff before and after: a missing one is not a payoff of 0
  const players = Object.keys(current.payoffs).filter((p) => p in previous.payoffs);
  const hasPayoffChange = players.some(
    (p) => current.payoffs[p] !== previous.payoffs[p]
  );
  const hasStrategyChange = Object.keys(current.strategies).some(
    (p) => current.strategies[p] !== previous.strategies[p]
  );

  if (!hasPayoffChange && !hasStrategyChange) return null;

  // Delta summary banner (2c)
  const totalPrevPayoff = players.reduce((s, p) => s + previous.payoffs[p], 0);
  const totalCurrPayoff = players.reduce((s, p) => s + current.payoffs[p], 0);
  const totalDelta = totalCurrPayoff - totalPrevPayoff;

  return (
    <div className="mt-4 space-y-3">
      {/* Summary banner */}
      {paramChanges && paramChanges.length > 0 && (
        <div className={cn(
          "rounded-lg px-3 py-2.5 text-xs",
          hasStrategyChange
            ? "bg-warning/10 border border-warning/20"
            : totalDelta >= 0
              ? "bg-success/10 border border-success/20"
              : "bg-destructive/10 border border-destructive/20"
        )}>
          <span className="font-medium text-foreground">
            {paramChanges.map(c => `${c.label}: ${c.from}→${c.to}`).join(", ")}
          </span>
          {hasStrategyChange ? (
            <span className="text-warning ml-1">Strategy shifted.</span>
          ) : (
            <span className={cn("ml-1", totalDelta >= 0 ? "text-success" : "text-destructive")}>
              Joint payoff change: {totalDelta >= 0 ? "+" : ""}{formatDisplayNumber(totalDelta)}
            </span>
          )}
        </div>
      )}

      {/* Detailed payoff cards */}
      {hasPayoffChange && (
        <div className="rounded-lg border border-line bg-background-elevated p-3">
          <p className="text-xs font-medium text-foreground-muted uppercase tracking-wider mb-2">
            Impact of parameter changes
          </p>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
            {players.map((player) => {
              const prev = previous.payoffs[player];
              const curr = current.payoffs[player];
              const delta = curr - prev;

              return (
                <div
                  key={player}
                  className="rounded-md border border-line bg-background-elevated px-3 py-2"
                >
                  <p className="text-xs text-foreground-muted mb-1">{player}</p>
                  <div className="flex items-baseline gap-2">
                    <span className="text-sm font-medium text-foreground">
                      {formatDisplayNumber(curr)}
                    </span>
                    {delta !== 0 && (
                      <span
                        className={cn(
                          "text-xs font-medium",
                          delta > 0 && "text-success",
                          delta < 0 && "text-destructive"
                        )}
                      >
                        {delta > 0 ? "+" : ""}
                        {formatDisplayNumber(delta)}
                      </span>
                    )}
                  </div>
                  <div className="text-xs text-foreground-muted">
                    was {formatDisplayNumber(prev)}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Strategy change callout */}
      {hasStrategyChange && (
        <div className="rounded-md bg-warning/10 border border-warning/30 px-3 py-2">
          <p className="text-xs font-medium text-warning">
            Equilibrium strategy changed
          </p>
          <div className="flex flex-wrap gap-2 mt-1">
            {Object.entries(current.strategies).map(([player, action]) => {
              const prevAction = previous.strategies[player];
              if (action === prevAction) return null;
              return (
                <span key={player} className="text-xs text-foreground-muted">
                  {player}:{" "}
                  <span className="line-through text-destructive">{prevAction}</span>
                  {" → "}
                  <span className="text-success">{action}</span>
                </span>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Main component                                                     */
/* ------------------------------------------------------------------ */

// localStorage key for history persistence
const HISTORY_STORAGE_KEY_PREFIX = "wraith-whatif-history-";

export function AssumptionSliders({
  parameters,
  onRefine,
  isRefining,
  previousEquilibrium,
  currentEquilibrium,
  className,
  sessionId,
}: AssumptionSlidersProps) {
  const entries = React.useMemo(
    () =>
      Object.entries(parameters).sort(
        ([, a], [, b]) => b.max - b.min - (a.max - a.min)
      ),
    [parameters]
  );
  const [localValues, setLocalValues] = React.useState<Record<string, number>>(
    () =>
      Object.fromEntries(
        entries.map(([k, v]) => [k, v.current])
      )
  );

  // Track last submitted values for delta summary
  const [lastSubmittedValues, setLastSubmittedValues] = React.useState<Record<string, number> | null>(null);

  // History trail (2d) — max 3 entries, persisted to localStorage
  const [history, setHistory] = React.useState<HistoryEntry[]>(() => {
    if (typeof window === "undefined" || !sessionId) return [];
    try {
      const stored = localStorage.getItem(`${HISTORY_STORAGE_KEY_PREFIX}${sessionId}`);
      return stored ? JSON.parse(stored) : [];
    } catch {
      return [];
    }
  });
  const [showHistory, setShowHistory] = React.useState(false);

  // Persist history to localStorage whenever it changes
  React.useEffect(() => {
    if (typeof window === "undefined" || !sessionId) return;
    try {
      if (history.length > 0) {
        localStorage.setItem(`${HISTORY_STORAGE_KEY_PREFIX}${sessionId}`, JSON.stringify(history));
      } else {
        localStorage.removeItem(`${HISTORY_STORAGE_KEY_PREFIX}${sessionId}`);
      }
    } catch {
      // Ignore localStorage errors (quota, privacy mode, etc.)
    }
  }, [history, sessionId]);

  const paramSnapshot = JSON.stringify(
    Object.fromEntries(
      entries.map(([k, v]) => [k, v.current])
    )
  );
  React.useEffect(() => {
    setLocalValues(
      Object.fromEntries(entries.map(([k, v]) => [k, v.current]))
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps -- paramSnapshot serialises entries; using entries directly would over-trigger
  }, [paramSnapshot]);

  const handleSliderChange = (key: string, value: number[]) => {
    setLocalValues((prev) => ({ ...prev, [key]: value[0] ?? 0 }));
  };

  const handleReanalyze = () => {
    // Save current values for delta summary
    setLastSubmittedValues({ ...localValues });

    // Add to history if we have a current equilibrium
    if (currentEquilibrium) {
      const strategyStr = Object.entries(currentEquilibrium.strategies)
        .map(([p, s]) => `${p}: ${s}`)
        .join(", ");
      setHistory((prev) => [
        { values: { ...localValues }, strategy: strategyStr, timestamp: Date.now() },
        ...prev,
      ].slice(0, 3));
    }

    onRefine(localValues);
  };

  const handleReset = () => {
    setLocalValues(
      Object.fromEntries(entries.map(([k, v]) => [k, v.current]))
    );
  };

  const handleApplyPreset = (preset: PresetScenario) => {
    const values = preset.getValues(parameters);
    // Snap to step boundaries with improved precision
    // Use floor/ceil based on distance to avoid systematic rounding bias
    const snapped = Object.fromEntries(
      Object.entries(values).map(([k, v]) => {
        const p = parameters[k];
        if (!p) return [k, v];

        // Calculate the number of steps from min
        const stepsFromMin = (v - p.min) / p.step;

        // Use the closest step, handling floating-point precision
        // Add small epsilon to avoid floating-point comparison issues
        const floorSteps = Math.floor(stepsFromMin + 1e-9);
        const ceilSteps = Math.ceil(stepsFromMin - 1e-9);

        // Choose the step that's closest to the target value
        const floorValue = p.min + floorSteps * p.step;
        const ceilValue = p.min + ceilSteps * p.step;

        const stepped = Math.abs(v - floorValue) <= Math.abs(v - ceilValue)
          ? floorValue
          : ceilValue;

        // Clamp to valid range and fix floating-point precision
        const clamped = Math.min(p.max, Math.max(p.min, stepped));
        // Round to step precision to avoid floating-point artifacts
        const precision = Math.max(0, -Math.floor(Math.log10(p.step)));
        return [k, Number(clamped.toFixed(precision))];
      })
    );
    setLocalValues(snapped);
  };

  const handleRestoreHistory = (entry: HistoryEntry) => {
    setLocalValues(entry.values);
    setShowHistory(false);
  };

  // Compute param changes for delta summary
  const paramChanges = lastSubmittedValues
    ? entries
        .filter(([k]) => lastSubmittedValues[k] !== parameters[k]?.current)
        .map(([k, p]) => ({
          key: k,
          from: parameters[k]?.current ?? 0,
          to: lastSubmittedValues[k] ?? 0,
          label: p.label,
        }))
        .filter((c) => c.from !== c.to)
    : [];

  if (entries.length === 0) {
    return (
      <GlassCard className={cn("p-4 border-dashed border-line", className)}>
        <div className="flex items-center gap-3">
          <SlidersHorizontal className="h-4 w-4 text-foreground-muted shrink-0" />
          <p className="text-sm text-foreground-muted">
            No adjustable parameters detected. Add specific numbers to your scenario to unlock.
          </p>
        </div>
      </GlassCard>
    );
  }

  return (
    <GlassCard className={cn("p-6", className)}>
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-semibold text-foreground">
          What-if Analysis
        </h2>
        <div className="flex items-center gap-1.5">
          {history.length > 0 && (
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-7 w-7"
                    aria-label="Previous explorations"
                    aria-expanded={showHistory}
                    onClick={() => setShowHistory((o) => !o)}
                  >
                    <History className="h-3.5 w-3.5" />
                  </Button>
                </TooltipTrigger>
                <TooltipContent side="top">
                  <p className="text-xs">Previous explorations</p>
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>
          )}
          <TooltipProvider>
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-7 w-7"
                  aria-label="Reset to original values"
                  onClick={handleReset}
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                </Button>
              </TooltipTrigger>
              <TooltipContent side="top">
                <p className="text-xs">Reset to original values</p>
              </TooltipContent>
            </Tooltip>
          </TooltipProvider>
        </div>
      </div>

      <p className="text-xs text-foreground-muted mb-4">
        Adjust assumptions below and re-analyze to see how results change.
      </p>

      {/* Preset scenario buttons (2a) */}
      <div className="flex flex-wrap gap-2 mb-5">
        {PRESET_SCENARIOS.map((preset) => (
          <TooltipProvider key={preset.label}>
            <Tooltip>
              <TooltipTrigger asChild>
                <button
                  type="button"
                  onClick={() => handleApplyPreset(preset)}
                  disabled={isRefining}
                  className={cn(
                    "focus-ring text-xs px-2.5 py-1 rounded-md border transition-colors",
                    "border-line bg-background-elevated text-foreground-muted",
                    "hover:border-line-strong hover:text-foreground",
                    "disabled:opacity-50 disabled:cursor-not-allowed"
                  )}
                >
                  {preset.label}
                </button>
              </TooltipTrigger>
              <TooltipContent side="top">
                <p className="text-xs">{preset.description}</p>
              </TooltipContent>
            </Tooltip>
          </TooltipProvider>
        ))}
      </div>

      {/* History trail (2d) */}
      {showHistory && history.length > 0 && (
        <div className="mb-5 rounded-lg border border-line bg-background-elevated p-3 space-y-2">
          <p className="text-xs font-medium text-foreground-muted uppercase tracking-wider">
            Previous explorations
          </p>
          {history.map((entry, idx) => (
            <button
              key={entry.timestamp}
              type="button"
              onClick={() => handleRestoreHistory(entry)}
              className="focus-ring w-full text-left rounded-md border border-line bg-background-card px-3 py-2 hover:border-line-strong transition-colors"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs text-foreground-muted">
                  Run {history.length - idx}
                </span>
                <span className="text-xs text-foreground-muted">
                  {new Date(entry.timestamp).toLocaleTimeString()}
                </span>
              </div>
              <p className="text-xs text-foreground mt-0.5 truncate">
                {entry.strategy}
              </p>
            </button>
          ))}
        </div>
      )}

      {/* Parameter sliders with tooltips (2b) */}
      <div className="space-y-6">
        {entries.map(([key, param]) => {
          const description = getParamDescription(key, param.label);
          return (
            <div key={key} className="space-y-2">
              <div className="flex justify-between items-center">
                <div className="flex items-center gap-1.5">
                  <span className="text-sm font-medium text-foreground">{param.label}</span>
                  {description && (
                    <TooltipProvider>
                      <Tooltip>
                        <TooltipTrigger asChild>
                          <button
                            type="button"
                            aria-label={`About ${param.label}`}
                            className="focus-ring rounded-sm text-foreground-muted cursor-help"
                          >
                            <Info className="h-3.5 w-3.5" />
                          </button>
                        </TooltipTrigger>
                        <TooltipContent side="top" className="max-w-xs">
                          <p className="text-xs">{description}</p>
                        </TooltipContent>
                      </Tooltip>
                    </TooltipProvider>
                  )}
                </div>
                <span className="text-sm text-foreground-muted tabular-nums">
                  {localValues[key] ?? param.current}
                </span>
              </div>
              <Slider
                aria-label={param.label}
                value={[localValues[key] ?? param.current]}
                min={param.min}
                max={param.max}
                step={param.step}
                onValueChange={(v) => handleSliderChange(key, v)}
                disabled={isRefining}
              />
              <div className="flex justify-between text-xs text-foreground-muted">
                <span>{param.min}</span>
                <span>{param.max}</span>
              </div>
            </div>
          );
        })}
        <Button
          onClick={handleReanalyze}
          disabled={isRefining}
          className="w-full sm:w-auto"
        >
          {isRefining ? "Re-analyzing…" : "Re-analyze"}
        </Button>
      </div>

      {/* Comparison overlay with delta summary */}
      {previousEquilibrium && currentEquilibrium && (
        <PayoffDelta
          previous={previousEquilibrium}
          current={currentEquilibrium}
          paramChanges={paramChanges}
        />
      )}
    </GlassCard>
  );
}
