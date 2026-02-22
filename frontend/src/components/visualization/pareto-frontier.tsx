"use client";

import {
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceDot,
  Line,
  ComposedChart,
} from "recharts";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import { formatDisplayNumber } from "@/lib/format-display-number";

interface ParetoPoint {
  x: number;
  y: number;
  label?: string;
}

interface ParetoFrontierProps {
  feasiblePoints: ParetoPoint[];
  frontierPoints: ParetoPoint[];
  disagreementPoint: ParetoPoint;
  solutionPoint: ParetoPoint;
  xLabel?: string;
  yLabel?: string;
  className?: string;
}

export function ParetoFrontier({
  feasiblePoints,
  frontierPoints,
  disagreementPoint,
  solutionPoint,
  xLabel = "Player 1 Payoff",
  yLabel = "Player 2 Payoff",
  className,
}: ParetoFrontierProps) {
  if (frontierPoints.length === 0 && feasiblePoints.length === 0) {
    return (
      <GlassCard className={cn("p-8 text-center text-sm text-foreground-muted", className)}>
        No Pareto frontier data available.
      </GlassCard>
    );
  }

  // Sort frontier points by x for a smooth line
  const sortedFrontier = [...frontierPoints].sort((a, b) => a.x - b.x);

  // If disagreement and solution overlap, offset solution slightly for visibility
  const pointsOverlap =
    Math.abs(disagreementPoint.x - solutionPoint.x) < 0.01 &&
    Math.abs(disagreementPoint.y - solutionPoint.y) < 0.01;
  const displaySolution = pointsOverlap
    ? { ...solutionPoint, x: solutionPoint.x + 0.5, y: solutionPoint.y + 0.5 }
    : solutionPoint;

  return (
    <GlassCard className={cn("p-4", className)}>
      <ResponsiveContainer width="100%" height={320}>
        <ComposedChart margin={{ top: 16, right: 24, left: 8, bottom: 8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
          <XAxis
            dataKey="x"
            type="number"
            name={xLabel}
            tick={{ fill: "#a1a1aa", fontSize: 11 }}
            stroke="#52525b"
            label={{ value: xLabel, position: "insideBottom", offset: -4, fill: "#a1a1aa", fontSize: 11 }}
          />
          <YAxis
            dataKey="y"
            type="number"
            name={yLabel}
            tick={{ fill: "#a1a1aa", fontSize: 11 }}
            stroke="#52525b"
            label={{ value: yLabel, angle: -90, position: "insideLeft", fill: "#a1a1aa", fontSize: 11 }}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: "#27272a",
              border: "1px solid #3f3f46",
              borderRadius: "8px",
              fontSize: 12,
            }}
            labelStyle={{ color: "#fafafa" }}
            itemStyle={{ color: "#e4e4e7" }}
            formatter={(value: number | undefined, name: string | undefined) => [value != null ? formatDisplayNumber(value) : "", name ?? ""]}
          />

          {/* Feasible set points */}
          <Scatter
            name="Feasible Outcomes"
            data={feasiblePoints}
            fill="#52525b"
            fillOpacity={0.4}
            r={3}
          />

          {/* Pareto frontier line */}
          <Scatter
            name="Pareto Frontier"
            data={sortedFrontier}
            fill="#22c55e"
            fillOpacity={0.8}
            r={4}
            line={{ stroke: "#22c55e", strokeWidth: 2 }}
          />

          {/* Disagreement point */}
          <Scatter
            name="Disagreement Point"
            data={[disagreementPoint]}
            fill="#ef4444"
            r={7}
            shape="diamond"
          />

          {/* Solution point */}
          <Scatter
            name="Solution"
            data={[displaySolution]}
            fill="#3b82f6"
            r={8}
            shape="star"
          />
        </ComposedChart>
      </ResponsiveContainer>

      {/* Legend */}
      <div className="flex flex-wrap gap-4 mt-2 px-2 text-xs text-foreground-muted">
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-2.5 h-2.5 rounded-full bg-zinc-500/40" />
          Feasible
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-2.5 h-2.5 rounded-full bg-green-500" />
          Pareto Frontier
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-2.5 h-2.5 rounded bg-red-500 rotate-45 scale-75" />
          Disagreement
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-3 h-3 text-blue-500">&#9733;</span>
          Solution
        </span>
      </div>
      {pointsOverlap && (
        <p className="text-xs text-foreground-muted mt-2 px-2 italic">
          Note: Solution point offset for visibility (same as disagreement).
        </p>
      )}
    </GlassCard>
  );
}
