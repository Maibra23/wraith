"use client";

import * as React from "react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { PayoffMatrix } from "@/components/visualization/payoff-matrix";
import { LazyPayoffChart } from "@/components/visualization/lazy-chart";
import { GameTree } from "@/components/visualization/game-tree";
import { ParetoFrontier } from "@/components/visualization/pareto-frontier";
import { StrategyTimeline } from "@/components/visualization/strategy-timeline";
import { StrategySimplex } from "@/components/visualization/strategy-simplex";
import { ShapleyBreakdown } from "@/components/visualization/shapley-breakdown";
import { cn } from "@/lib/utils";
import type {
  VisualizationData,
  EquilibriumResult,
  VisualizationType,
} from "@/types/analysis";

interface VisualizationTabsProps {
  data: VisualizationData[] | VisualizationData | null;
  equilibrium?: EquilibriumResult | null;
  className?: string;
}

const TYPE_LABELS: Record<VisualizationType, string> = {
  matrix: "Matrix",
  bar: "Chart",
  game_tree: "Game Tree",
  pareto_frontier: "Pareto Frontier",
  timeline: "Timeline",
  strategy_simplex: "Mixed Strategy",
  shapley_breakdown: "Shapley Values",
  none: "None",
};

/** Normalise backend response: accept single object (legacy) or array. */
function normaliseViz(
  raw: VisualizationData[] | VisualizationData | null,
  equilibrium?: EquilibriumResult | null
): VisualizationData[] {
  if (!raw) return [];

  const arr = Array.isArray(raw) ? raw : [raw];
  const filtered = arr.filter((v) => v.type !== "none");

  // If there's equilibrium payoff data and no bar chart exists, synthesise one.
  if (
    equilibrium?.payoffs &&
    Object.keys(equilibrium.payoffs).length > 0 &&
    !filtered.some((v) => v.type === "bar")
  ) {
    filtered.push({
      type: "bar",
      title: "Equilibrium Payoffs",
      description: "Payoff comparison across players at equilibrium",
      data: {
        labels: Object.keys(equilibrium.payoffs),
        values: Object.values(equilibrium.payoffs),
      },
    });
  }

  return filtered;
}

function renderVisualization(
  viz: VisualizationData,
  equilibrium?: EquilibriumResult | null
): React.ReactNode {
  const d = viz.data as Record<string, any>;

  switch (viz.type) {
    case "matrix": {
      const hasMatrix =
        Array.isArray(d.rows) &&
        Array.isArray(d.cols) &&
        Array.isArray(d.cells);
      if (!hasMatrix) {
        return <EmptyState message="No matrix data for this analysis." />;
      }
      return (
        <PayoffMatrix
          rows={d.rows}
          cols={d.cols}
          cells={d.cells}
          equilibrium={equilibrium}
          player1Label={d.player1_label}
          player2Label={d.player2_label}
          extraPlayers={d.extra_players}
        />
      );
    }

    case "bar": {
      const labels = d.labels as string[] | undefined;
      const values = d.values as number[] | undefined;
      if (!Array.isArray(labels) || !Array.isArray(values)) {
        return <EmptyState message="No chart data for this analysis." />;
      }
      const chartData = labels.map((label: string, i: number) => ({
        name: label,
        value: values[i] ?? 0,
      }));
      return (
        <LazyPayoffChart
          data={chartData}
          bars={[
            {
              dataKey: "value",
              color: "#3b82f6",
              name: "Payoff",
            },
          ]}
        />
      );
    }

    case "game_tree": {
      const nodes = d.nodes as any[] | undefined;
      const edges = d.edges as any[] | undefined;
      if (!Array.isArray(nodes) || !Array.isArray(edges)) {
        return <EmptyState message="No game tree data for this analysis." />;
      }
      return <GameTree nodes={nodes} edges={edges} />;
    }

    case "pareto_frontier": {
      return (
        <ParetoFrontier
          feasiblePoints={d.feasible_points ?? []}
          frontierPoints={d.frontier_points ?? []}
          disagreementPoint={d.disagreement_point ?? { x: 0, y: 0 }}
          solutionPoint={d.solution_point ?? { x: 0, y: 0 }}
          xLabel={d.x_label}
          yLabel={d.y_label}
        />
      );
    }

    case "timeline": {
      const rounds = d.rounds as any[] | undefined;
      const players = d.players as string[] | undefined;
      if (!Array.isArray(rounds) || !Array.isArray(players)) {
        return <EmptyState message="No timeline data for this analysis." />;
      }
      return (
        <StrategyTimeline
          rounds={rounds}
          players={players}
          metric={d.metric}
        />
      );
    }

    case "strategy_simplex": {
      const mixes = d.mixes as any[] | undefined;
      if (!Array.isArray(mixes)) {
        return <EmptyState message="No mixed strategy data for this analysis." />;
      }
      return (
        <StrategySimplex
          mixes={mixes}
          expectedPayoffs={d.expected_payoffs}
        />
      );
    }

    case "shapley_breakdown": {
      const players = d.players as any[] | undefined;
      if (!Array.isArray(players)) {
        return <EmptyState message="No Shapley value data for this analysis." />;
      }
      return (
        <ShapleyBreakdown
          players={players}
          grandCoalitionValue={d.grand_coalition_value ?? 0}
        />
      );
    }

    default:
      return <EmptyState message="Unsupported visualization type." />;
  }
}

function EmptyState({ message }: { message: string }) {
  return (
    <div className="rounded-2xl border border-zinc-800/50 bg-zinc-900/40 p-8 text-center text-sm text-foreground-muted">
      {message}
    </div>
  );
}

export function VisualizationTabs({
  data,
  equilibrium,
  className,
}: VisualizationTabsProps) {
  const visualizations = React.useMemo(
    () => normaliseViz(data, equilibrium),
    [data, equilibrium]
  );

  if (visualizations.length === 0) {
    return (
      <div className={cn("w-full", className)}>
        <EmptyState message="No visualizations available for this analysis." />
      </div>
    );
  }

  // Single visualization — no tabs needed
  if (visualizations.length === 1) {
    const viz = visualizations[0];
    return (
      <div className={cn("w-full space-y-2", className)}>
        {viz.title && (
          <h3 className="text-sm font-medium text-foreground">{viz.title}</h3>
        )}
        {viz.description && (
          <p className="text-xs text-foreground-muted">{viz.description}</p>
        )}
        {renderVisualization(viz, equilibrium)}
      </div>
    );
  }

  const defaultTab = visualizations[0].type + "-0";

  return (
    <Tabs defaultValue={defaultTab} className={cn("w-full", className)}>
      <TabsList
        className="flex w-full overflow-x-auto"
        style={{ gridTemplateColumns: `repeat(${visualizations.length}, 1fr)` }}
      >
        {visualizations.map((viz, i) => (
          <TabsTrigger
            key={`${viz.type}-${i}`}
            value={`${viz.type}-${i}`}
            className="text-xs whitespace-nowrap"
          >
            {viz.title || TYPE_LABELS[viz.type] || viz.type}
          </TabsTrigger>
        ))}
      </TabsList>

      {visualizations.map((viz, i) => (
        <TabsContent
          key={`${viz.type}-${i}`}
          value={`${viz.type}-${i}`}
          className="mt-4 space-y-2"
        >
          {viz.description && (
            <p className="text-xs text-foreground-muted px-1">
              {viz.description}
            </p>
          )}
          {renderVisualization(viz, equilibrium)}
        </TabsContent>
      ))}
    </Tabs>
  );
}
