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
import { chartTheme, SCREEN_CHART } from "@/lib/chart-colors";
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
  const theme = chartTheme(printMode);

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
          <CartesianGrid strokeDasharray="3 3" stroke={theme.grid} />
          <XAxis
            dataKey="x"
            type="number"
            name={xLabel}
            tick={{ fill: theme.tick, fontSize: 11 }}
            stroke={theme.axis}
            label={{ value: xLabel, position: "insideBottom", offset: -4, fill: theme.tick, fontSize: 11 }}
          />
          <YAxis
            dataKey="y"
            type="number"
            name={yLabel}
            tick={{ fill: theme.tick, fontSize: 11 }}
            stroke={theme.axis}
            label={{ value: yLabel, angle: -90, position: "insideLeft", fill: theme.tick, fontSize: 11 }}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: theme.tooltipBg,
              border: `1px solid ${theme.tooltipBorder}`,
              borderRadius: "8px",
              fontSize: 12,
            }}
            labelStyle={{ color: theme.tooltipLabel }}
            itemStyle={{ color: theme.tooltipItem }}
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const pt = payload[0]?.payload as { x?: number; y?: number; label?: string } | undefined;
              if (!pt) return null;
              const series = payload[0]?.name ?? "";
              return (
                <div
                  className={cn("rounded-lg border px-3 py-2 text-xs", !printMode && "border-line bg-background-elevated")}
                  style={printMode ? { borderColor: PRINT_COLORS.border, backgroundColor: PRINT_COLORS.background } : undefined}
                >
                  {series && <p className={cn("font-medium mb-1", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{series}</p>}
                  {pt.label && <p className={cn("mb-1", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>{pt.label}</p>}
                  <p style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{xLabel}: {pt.x != null ? formatDisplayNumber(pt.x) : "n/a"}</p>
                  <p style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{yLabel}: {pt.y != null ? formatDisplayNumber(pt.y) : "n/a"}</p>
                </div>
              );
            }}
          />

          {/* Feasible set points */}
          <Scatter
            name="Feasible Outcomes"
            isAnimationActive={!printMode}
            data={feasiblePoints}
            fill={printMode ? "#52525b" : SCREEN_CHART.muted}
            fillOpacity={printMode ? 0.4 : 0.6}
            r={3}
          />

          {/* Pareto frontier line */}
          <Scatter
            name="Pareto Frontier"
            isAnimationActive={!printMode}
            data={sortedFrontier}
            fill={printMode ? "#22c55e" : SCREEN_CHART.success}
            fillOpacity={0.8}
            r={4}
            line={{ stroke: printMode ? "#22c55e" : SCREEN_CHART.success, strokeWidth: 2 }}
          />

          {/* Disagreement point */}
          <Scatter
            name="Disagreement Point"
            isAnimationActive={!printMode}
            data={[disagreementPoint]}
            fill={printMode ? "#ef4444" : SCREEN_CHART.danger}
            r={7}
            shape="diamond"
          />

          {/* Solution point */}
          <Scatter
            name="Solution"
            isAnimationActive={!printMode}
            data={[displaySolution]}
            fill={printMode ? "#3b82f6" : SCREEN_CHART.text}
            r={8}
            shape="star"
          />
        </ComposedChart>
      </ResponsiveContainer>

      {/* Legend */}
      <div className={cn("flex flex-wrap gap-4 mt-2 px-2 text-xs", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-2.5 h-2.5 rounded-full bg-foreground-muted/60" />
          Offers in the scenario
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-2.5 h-2.5 rounded-full bg-success" />
          Efficient splits
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-2.5 h-2.5 rounded bg-destructive rotate-45 scale-75" />
          No deal
        </span>
        <span className="flex items-center gap-1.5">
          <span className={cn("inline-block w-3 h-3", printMode ? "text-blue-500" : "text-foreground")}>&#9733;</span>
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
