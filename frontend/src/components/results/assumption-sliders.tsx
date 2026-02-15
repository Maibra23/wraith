"use client";

import * as React from "react";
import { motion } from "framer-motion";
import { GlassCard } from "@/components/ui/glass-card";
import { Slider } from "@/components/ui/slider";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { toast } from "@/hooks/use-toast";
import type { InteractiveParam, EquilibriumResult } from "@/types/analysis";

interface AssumptionSlidersProps {
  parameters: Record<string, InteractiveParam>;
  onRefine: (values: Record<string, number>) => void;
  isRefining: boolean;
  /** Previous equilibrium before re-analysis, for comparison overlay. */
  previousEquilibrium?: EquilibriumResult | null;
  /** Current equilibrium after latest analysis. */
  currentEquilibrium?: EquilibriumResult | null;
  className?: string;
}

function PayoffDelta({
  previous,
  current,
}: {
  previous: EquilibriumResult;
  current: EquilibriumResult;
}) {
  const players = Object.keys(current.payoffs);
  const hasChange = players.some(
    (p) => current.payoffs[p] !== previous.payoffs[p]
  );

  if (!hasChange) return null;

  return (
    <div className="mt-4 rounded-lg border border-zinc-700/50 bg-zinc-800/30 p-3">
      <p className="text-xs font-medium text-foreground-muted uppercase tracking-wider mb-2">
        Impact of parameter changes
      </p>
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
        {players.map((player) => {
          const prev = previous.payoffs[player] ?? 0;
          const curr = current.payoffs[player] ?? 0;
          const delta = curr - prev;
          const isPositive = delta > 0;
          const isNegative = delta < 0;

          return (
            <div
              key={player}
              className="rounded-md border border-zinc-700/40 bg-zinc-800/50 px-3 py-2"
            >
              <p className="text-xs text-foreground-muted mb-1">{player}</p>
              <div className="flex items-baseline gap-2">
                <span className="text-sm font-medium text-foreground">
                  {curr.toFixed(2)}
                </span>
                {delta !== 0 && (
                  <span
                    className={cn(
                      "text-xs font-medium",
                      isPositive && "text-green-400",
                      isNegative && "text-red-400"
                    )}
                  >
                    {isPositive ? "+" : ""}
                    {delta.toFixed(2)}
                  </span>
                )}
              </div>
              <div className="text-[10px] text-foreground-muted">
                was {prev.toFixed(2)}
              </div>
            </div>
          );
        })}
      </div>

      {/* Strategy change callout */}
      {Object.keys(current.strategies).some(
        (p) => current.strategies[p] !== previous.strategies[p]
      ) && (
        <div className="mt-2 rounded-md bg-amber-500/10 border border-amber-500/30 px-3 py-2">
          <p className="text-xs font-medium text-amber-400">
            Equilibrium strategy changed
          </p>
          <div className="flex flex-wrap gap-2 mt-1">
            {Object.entries(current.strategies).map(([player, action]) => {
              const prevAction = previous.strategies[player];
              if (action === prevAction) return null;
              return (
                <span key={player} className="text-xs text-foreground-muted">
                  {player}:{" "}
                  <span className="line-through text-red-400/70">{prevAction}</span>
                  {" → "}
                  <span className="text-green-400">{action}</span>
                </span>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

export function AssumptionSliders({
  parameters,
  onRefine,
  isRefining,
  previousEquilibrium,
  currentEquilibrium,
  className,
}: AssumptionSlidersProps) {
  const entries = Object.entries(parameters);
  const [localValues, setLocalValues] = React.useState<Record<string, number>>(
    () =>
      Object.fromEntries(
        entries.map(([k, v]) => [k, v.current])
      )
  );
  const [justRefined, setJustRefined] = React.useState(false);

  const paramSnapshot = JSON.stringify(
    Object.fromEntries(
      entries.map(([k, v]) => [k, v.current])
    )
  );
  React.useEffect(() => {
    setLocalValues(
      Object.fromEntries(entries.map(([k, v]) => [k, v.current]))
    );
  }, [paramSnapshot]);

  // Show success toast when refine completes
  const prevRefining = React.useRef(isRefining);
  React.useEffect(() => {
    if (prevRefining.current && !isRefining) {
      // Just completed refining
      setJustRefined(true);
      toast({
        title: "Analysis updated",
        description: "Results have been recalculated with your new parameters.",
      });
      setTimeout(() => setJustRefined(false), 2000);
    }
    prevRefining.current = isRefining;
  }, [isRefining]);

  const handleSliderChange = (key: string, value: number[]) => {
    setLocalValues((prev) => ({ ...prev, [key]: value[0] ?? 0 }));
  };

  const handleReanalyze = () => {
    onRefine(localValues);
  };

  if (entries.length === 0) {
    return (
      <GlassCard className={cn("p-6 text-center", className)}>
        <p className="text-sm text-foreground-muted">
          No adjustable parameters available for this game type.
        </p>
      </GlassCard>
    );
  }

  return (
    <motion.div
      animate={justRefined ? {
        backgroundColor: ["rgba(245, 158, 11, 0.1)", "rgba(245, 158, 11, 0.05)", "rgba(0, 0, 0, 0)"],
      } : {}}
      transition={{ duration: 1.5, ease: "easeInOut" }}
    >
      <GlassCard className={cn("p-6", className)}>
        <h2 className="text-lg font-semibold text-foreground mb-4">
          What-if Analysis
        </h2>
        <p className="text-xs text-foreground-muted mb-4">
          Adjust assumptions below and re-analyze to see how results change.
        </p>
        <div className="space-y-6">
          {entries.map(([key, param]) => (
            <div key={key} className="space-y-2">
              <div className="flex justify-between items-center">
                <label className="text-sm font-medium text-foreground">
                  {param.label}
                </label>
                <span className="text-sm text-foreground-muted tabular-nums">
                  {localValues[key] ?? param.current}
                </span>
              </div>
              <Slider
                value={[localValues[key] ?? param.current]}
                min={param.min}
                max={param.max}
                step={param.step}
                onValueChange={(v) => handleSliderChange(key, v)}
                disabled={isRefining}
              />
            </div>
          ))}
          <motion.div whileTap={{ scale: 0.97 }}>
            <Button
              onClick={handleReanalyze}
              disabled={isRefining}
              className="w-full sm:w-auto"
            >
              {isRefining ? "Re-analyzing…" : "Re-analyze"}
            </Button>
          </motion.div>
        </div>

        {/* Comparison overlay */}
        {previousEquilibrium && currentEquilibrium && (
          <PayoffDelta
            previous={previousEquilibrium}
            current={currentEquilibrium}
          />
        )}
      </GlassCard>
    </motion.div>
  );
}
