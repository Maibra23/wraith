"use client";

import * as React from "react";
import { GlassCard } from "@/components/ui/glass-card";
import { Slider } from "@/components/ui/slider";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { InteractiveParam } from "@/types/analysis";

interface AssumptionSlidersProps {
  parameters: Record<string, InteractiveParam>;
  onRefine: (values: Record<string, number>) => void;
  isRefining: boolean;
  className?: string;
}

export function AssumptionSliders({
  parameters,
  onRefine,
  isRefining,
  className,
}: AssumptionSlidersProps) {
  const entries = Object.entries(parameters);
  const [localValues, setLocalValues] = React.useState<Record<string, number>>(
    () =>
      Object.fromEntries(
        entries.map(([k, v]) => [k, v.current])
      )
  );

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

  const handleSliderChange = (key: string, value: number[]) => {
    setLocalValues((prev) => ({ ...prev, [key]: value[0] ?? 0 }));
  };

  const handleReanalyze = () => {
    onRefine(localValues);
  };

  if (entries.length === 0) return null;

  return (
    <GlassCard className={cn("p-6", className)}>
      <h2 className="text-lg font-semibold text-foreground mb-4">
        Assumption sliders
      </h2>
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
        <Button
          onClick={handleReanalyze}
          disabled={isRefining}
          className="w-full sm:w-auto"
        >
          {isRefining ? "Re-analyzing…" : "Re-analyze"}
        </Button>
      </div>
    </GlassCard>
  );
}
