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
import { PRINT_COLORS } from "@/lib/export/print-styles";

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
  printMode?: boolean;
}

export function ParetoFrontier({
  feasiblePoints,
  frontierPoints,
  disagreementPoint,
  solutionPoint,
  xLabel = "Player 1 Payoff",
  yLabel = "Player 2 Payoff",
  className,
  printMode = false,
}: ParetoFrontierProps) {
  const gridStroke = printMode ? PRINT_COLORS.border : "#27272a";
  const axisStroke = printMode ? PRINT_COLORS.border : "#52525b";
  const tickFill = printMode ? PRINT_COLORS.text.primary : "#a1a1aa";
  const tooltipBg = printMode ? PRINT_COLORS.background : "#27272a";
  const tooltipBorder = printMode ? PRINT_COLORS.border : "#3f3f46";

  if (frontierPoints.length === 0 && feasiblePoints.length === 0) {
    const EmptyWrap = printMode ? "div" : GlassCard;
    const emptyStyle = printMode ? { backgroundColor: "#f9fafb", border: `1px solid ${PRINT_COLORS.border}`, borderRadius: "0.75rem", color: PRINT_COLORS.text.muted } : undefined;
    return (
      <EmptyWrap className={cn("p-8 text-center text-sm", !printMode && "text-foreground-muted", className)} style={emptyStyle}>
        No Pareto frontier data available.
      </EmptyWrap>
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

  const Wrapper = printMode ? "div" : GlassCard;
  const wrapperStyle = printMode ? { backgroundColor: "#f9fafb", border: `1px solid ${PRINT_COLORS.border}`, borderRadius: "0.75rem" } : undefined;

  return (
    <Wrapper className={cn("p-4", className)} style={wrapperStyle}>
      <ResponsiveContainer width="100%" height={320}>
        <ComposedChart margin={{ top: 16, right: 24, left: 8, bottom: 8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} />
          <XAxis
            dataKey="x"
            type="number"
            name={xLabel}
            tick={{ fill: tickFill, fontSize: 11 }}
            stroke={axisStroke}
            label={{ value: xLabel, position: "insideBottom", offset: -4, fill: tickFill, fontSize: 11 }}
          />
          <YAxis
            dataKey="y"
            type="number"
            name={yLabel}
            tick={{ fill: tickFill, fontSize: 11 }}
            stroke={axisStroke}
            label={{ value: yLabel, angle: -90, position: "insideLeft", fill: tickFill, fontSize: 11 }}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: tooltipBg,
              border: `1px solid ${tooltipBorder}`,
              borderRadius: "8px",
              fontSize: 12,
            }}
            labelStyle={{ color: printMode ? PRINT_COLORS.text.primary : "#fafafa" }}
            itemStyle={{ color: printMode ? PRINT_COLORS.text.secondary : "#e4e4e7" }}
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const pt = payload[0]?.payload as { x?: number; y?: number; label?: string } | undefined;
              if (!pt) return null;
              const series = payload[0]?.name ?? "";
              return (
                <div
                  className={cn("rounded-lg border px-3 py-2 text-xs shadow-lg", !printMode && "border-zinc-700 bg-zinc-800")}
                  style={printMode ? { borderColor: PRINT_COLORS.border, backgroundColor: PRINT_COLORS.background } : undefined}
                >
                  {series && <p className={cn("font-medium mb-1", !printMode && "text-zinc-200")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{series}</p>}
                  {pt.label && <p className={cn("mb-1", !printMode && "text-zinc-400")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>{pt.label}</p>}
                  <p style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{xLabel}: {pt.x != null ? formatDisplayNumber(pt.x) : "n/a"}</p>
                  <p style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{yLabel}: {pt.y != null ? formatDisplayNumber(pt.y) : "n/a"}</p>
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
      <div className={cn("flex flex-wrap gap-4 mt-2 px-2 text-xs", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-2.5 h-2.5 rounded-full bg-zinc-500/40" />
          Offers in the scenario
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-2.5 h-2.5 rounded-full bg-green-500" />
          Efficient splits
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-2.5 h-2.5 rounded bg-red-500 rotate-45 scale-75" />
          No deal
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-3 h-3 text-blue-500">&#9733;</span>
          Agreement
        </span>
      </div>
      {pointsOverlap && (
        <p className={cn("text-xs mt-2 px-2 italic", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
          Note: the agreement point is offset for visibility (it equals the no-deal point).
        </p>
      )}
    </Wrapper>
  );
}
