"use client";

import * as React from "react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { PayoffMatrix } from "@/components/visualization/payoff-matrix";
import { PayoffChart } from "@/components/visualization/payoff-chart";
import { cn } from "@/lib/utils";
import type { AnalysisResult, EquilibriumResult } from "@/types/analysis";

interface VisualizationTabsProps {
  data: AnalysisResult["visualization"] | null;
  equilibrium?: EquilibriumResult | null;
  className?: string;
}

export function VisualizationTabs({
  data,
  equilibrium,
  className,
}: VisualizationTabsProps) {
  const vis = data ?? { type: "none", data: {} };
  const { type, data: visData } = vis;

  const hasMatrix =
    type === "matrix" &&
    Array.isArray(visData.rows) &&
    Array.isArray(visData.cols) &&
    Array.isArray(visData.cells);

  const chartData = React.useMemo(() => {
    if (type === "bar" && Array.isArray(visData.labels) && Array.isArray(visData.values)) {
      return visData.labels.map((label: string, i: number) => ({
        name: label,
        value: visData.values![i] ?? 0,
      }));
    }
    if (equilibrium?.payoffs && Object.keys(equilibrium.payoffs).length > 0) {
      return Object.entries(equilibrium.payoffs).map(([name, value]) => ({
        name,
        Payoff: value,
      }));
    }
    return [];
  }, [type, visData, equilibrium?.payoffs]);

  return (
    <Tabs defaultValue="matrix" className={cn("w-full", className)}>
      <TabsList className="grid w-full grid-cols-2 max-w-[240px]">
        <TabsTrigger value="matrix">Matrix</TabsTrigger>
        <TabsTrigger value="chart">Chart</TabsTrigger>
      </TabsList>
      <TabsContent value="matrix" className="mt-4">
        {hasMatrix ? (
          <PayoffMatrix
            rows={visData.rows!}
            cols={visData.cols!}
            cells={visData.cells!}
            equilibrium={equilibrium}
          />
        ) : (
          <div className="rounded-2xl border border-zinc-800/50 bg-zinc-900/40 p-8 text-center text-sm text-foreground-muted">
            No matrix data for this analysis.
          </div>
        )}
      </TabsContent>
      <TabsContent value="chart" className="mt-4">
        {chartData.length > 0 ? (
          <PayoffChart
            data={chartData}
            bars={[
              {
                dataKey: Object.keys(chartData[0] ?? {}).find((k) => k !== "name") ?? "value",
                color: "#3b82f6",
                name: "Payoff",
              },
            ]}
          />
        ) : (
          <div className="rounded-2xl border border-zinc-800/50 bg-zinc-900/40 p-8 text-center text-sm text-foreground-muted">
            No chart data for this analysis.
          </div>
        )}
      </TabsContent>
    </Tabs>
  );
}
