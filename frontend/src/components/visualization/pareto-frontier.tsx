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

  // If disagreement and solution overlap, offset solution slightly for visibility.
  // Use 3% of the axis range so the offset scales with the data.
  const allPoints = [...feasiblePoints, ...frontierPoints, disagreementPoint, solutionPoint];
  const allX = allPoints.map((p) => p.x);
  const allY = allPoints.map((p) => p.y);
  const xRange = Math.max(1, Math.max(...allX) - Math.min(...allX));
  const yRange = Math.max(1, Math.max(...allY) - Math.min(...allY));
  const pointsOverlap =
    Math.abs(disagreementPoint.x - solutionPoint.x) < 0.01 * xRange &&
    Math.abs(disagreementPoint.y - solutionPoint.y) < 0.01 * yRange;
  const displaySolution = pointsOverlap
    ? { ...solutionPoint, x: solutionPoint.x + 0.03 * xRange, y: solutionPoint.y + 0.03 * yRange }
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
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const pt = payload[0]?.payload as { x?: number; y?: number; label?: string } | undefined;
              if (!pt) return null;
              const series = payload[0]?.name ?? "";
              return (
                <div className="rounded-lg border border-zinc-700 bg-zinc-800 px-3 py-2 text-xs shadow-lg">
                  {series && <p className="font-medium text-zinc-200 mb-1">{series}</p>}
                  {pt.label && <p className="text-zinc-400 mb-1">{pt.label}</p>}
                  <p className="text-zinc-300">{xLabel}: {pt.x != null ? formatDisplayNumber(pt.x) : "n/a"}</p>
                  <p className="text-zinc-300">{yLabel}: {pt.y != null ? formatDisplayNumber(pt.y) : "n/a"}</p>
                </div>
              );
            }}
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
          Solution (Recommended)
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
