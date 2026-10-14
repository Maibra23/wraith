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
  const gridStroke = printMode ? PRINT_COLORS.border : "#27272a";
  const axisStroke = printMode ? PRINT_COLORS.border : "#52525b";
  const tickFill = printMode ? PRINT_COLORS.text.primary : "#a1a1aa";
  const tooltipBg = printMode ? PRINT_COLORS.background : "#27272a";
  const tooltipBorder = printMode ? PRINT_COLORS.border : "#3f3f46";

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
          <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} />
          <XAxis
            dataKey="value"
            type="number"
            name={xLabel}
            tick={{ fill: tickFill, fontSize: 11 }}
            stroke={axisStroke}
            label={{
              value: xLabel,
              position: "insideBottom",
              offset: -4,
              fill: tickFill,
              fontSize: 11,
            }}
          />
          <YAxis
            dataKey="bid"
            type="number"
            name={yLabel}
            tick={{ fill: tickFill, fontSize: 11 }}
            stroke={axisStroke}
            label={{
              value: yLabel,
              angle: -90,
              position: "insideLeft",
              fill: tickFill,
              fontSize: 11,
            }}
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
              const pt = payload[0]?.payload as { value?: number; bid?: number; label?: string } | undefined;
              if (!pt) return null;
              return (
                <div className={cn("rounded-lg border px-3 py-2 text-xs shadow-lg", !printMode && "border-zinc-700 bg-zinc-800")} style={printMode ? { borderColor: PRINT_COLORS.border, backgroundColor: PRINT_COLORS.background } : undefined}>
                  {pt.label && <p className={cn("font-medium mb-1", !printMode && "text-zinc-200")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{pt.label}</p>}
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
              stroke="#22c55e"
              strokeWidth={2}
              dot={false}
              name={
                curveType === "second_price"
                  ? "b(v) = v"
                  : curveType === "all_pay"
                    ? "b(v) = (n-1)/n × vⁿ / v_maxⁿ⁻¹"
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
              fill="#3b82f6"
              fillOpacity={0.9}
              r={6}
            />
          )}
          <Legend
            wrapperStyle={{ fontSize: 11 }}
            formatter={(value) => <span style={{ color: tickFill }}>{value}</span>}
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
