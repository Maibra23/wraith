"use client";

import {
  ComposedChart,
  Line,
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import { chartTheme, SCREEN_CHART } from "@/lib/chart-colors";
import { formatDisplayNumber } from "@/lib/format-display-number";
import { PRINT_COLORS } from "@/lib/export/print-styles";

interface CurvePoint {
  value: number;
  bid: number;
}

interface BidderPoint {
  label: string;
  value: number;
  bid: number;
}

interface BidStrategyChartProps {
  curvePoints: CurvePoint[];
  bidderPoints: BidderPoint[];
  xLabel?: string;
  yLabel?: string;
  curveType?: string;
  className?: string;
  printMode?: boolean;
}

export function BidStrategyChart({
  curvePoints,
  bidderPoints,
  xLabel = "Value",
  yLabel = "Optimal bid",
  curveType,
  className,
  printMode = false,
}: BidStrategyChartProps) {
  const theme = chartTheme(printMode);

  if (curvePoints.length === 0 && bidderPoints.length === 0) {
    const EmptyWrap = printMode ? "div" : GlassCard;
    const emptyStyle = printMode ? { backgroundColor: "#f9fafb", border: `1px solid ${PRINT_COLORS.border}`, borderRadius: "0.75rem", color: PRINT_COLORS.text.muted } : undefined;
    return (
      <EmptyWrap className={cn("p-8 text-center text-sm", !printMode && "text-foreground-muted", className)} style={emptyStyle}>
        No bid strategy data available.
      </EmptyWrap>
    );
  }

  const Wrapper = printMode ? "div" : GlassCard;
  const wrapperStyle = printMode ? { backgroundColor: "#f9fafb", border: `1px solid ${PRINT_COLORS.border}`, borderRadius: "0.75rem" } : undefined;

  return (
    <Wrapper className={cn("p-4", className)} style={wrapperStyle}>
      <ResponsiveContainer width="100%" height={320}>
        <ComposedChart
          data={curvePoints}
          margin={{ top: 8, right: 16, left: 0, bottom: 8 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke={theme.grid} />
          <XAxis
            dataKey="value"
            type="number"
            name={xLabel}
            tick={{ fill: theme.tick, fontSize: 11 }}
            stroke={theme.axis}
            label={{
              value: xLabel,
              position: "insideBottom",
              offset: -4,
              fill: theme.tick,
              fontSize: 11,
            }}
          />
          <YAxis
            dataKey="bid"
            type="number"
            name={yLabel}
            tick={{ fill: theme.tick, fontSize: 11 }}
            stroke={theme.axis}
            label={{
              value: yLabel,
              angle: -90,
              position: "insideLeft",
              fill: theme.tick,
              fontSize: 11,
            }}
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
              const pt = payload[0]?.payload as { value?: number; bid?: number; label?: string } | undefined;
              if (!pt) return null;
              return (
                <div className={cn("rounded-lg border px-3 py-2 text-xs", !printMode && "border-line bg-background-elevated")} style={printMode ? { borderColor: PRINT_COLORS.border, backgroundColor: PRINT_COLORS.background } : undefined}>
                  {pt.label && <p className={cn("font-medium mb-1", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{pt.label}</p>}
                  <p style={printMode ? { color: PRINT_COLORS.text.secondary } : undefined}>{xLabel}: {pt.value != null ? formatDisplayNumber(pt.value) : "n/a"}</p>
                  <p style={printMode ? { color: PRINT_COLORS.text.secondary } : undefined}>{yLabel}: {pt.bid != null ? formatDisplayNumber(pt.bid) : "n/a"}</p>
                </div>
              );
            }}
          />
          {curvePoints.length > 0 && (
            <Line
              type="monotone"
              dataKey="bid"
              stroke={printMode ? "#22c55e" : SCREEN_CHART.success}
              strokeWidth={2}
              dot={false}
              isAnimationActive={!printMode}
              name={
                curveType === "second_price"
                  ? "b(v) = v"
                  : curveType === "all_pay"
                    ? "b(v) = (n-1)/n × vⁿ / v_maxⁿ⁻¹"
                    : curveType === "common_value"
                    ? "b(t) = t×(n-1)(n+2)/(2n²)"
                    : "b(v) = v×(n-1)/n"
              }
            />
          )}
          {bidderPoints.length > 0 && (
            <Scatter
              name="Bidders"
              data={bidderPoints}
              dataKey="bid"
              xAxisId={0}
              yAxisId={0}
              fill={printMode ? "#3b82f6" : SCREEN_CHART.playerA}
              fillOpacity={0.9}
              r={6}
              isAnimationActive={!printMode}
            />
          )}
          <Legend
            wrapperStyle={{ fontSize: 11 }}
            formatter={(value) => <span style={{ color: theme.tick }}>{value}</span>}
          />
        </ComposedChart>
      </ResponsiveContainer>
      {bidderPoints.length > 0 && (
        <div className={cn("mt-2 flex flex-wrap gap-3 text-xs", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
          {bidderPoints.map((bp) => (
            <span key={bp.label}>
              {bp.label}: value={formatDisplayNumber(bp.value)}, bid={formatDisplayNumber(bp.bid)}
            </span>
          ))}
        </div>
      )}
    </Wrapper>
  );
}
