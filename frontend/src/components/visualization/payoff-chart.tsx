"use client";

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
  ReferenceLine,
  LabelList,
} from "recharts";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import { chartTheme, seriesColors, SCREEN_CHART } from "@/lib/chart-colors";
import { formatDisplayNumber } from "@/lib/format-display-number";
import { PRINT_COLORS } from "@/lib/export/print-styles";

interface PayoffChartProps {
  data: Array<{ name: string; [key: string]: string | number }>;
  bars?: Array<{ dataKey: string; color: string; name?: string }>;
  className?: string;
  printMode?: boolean;
}

/** Value above a bar; inside the end of a negative bar (below it would collide with the axis labels). */
function BarValueLabel(props: { x?: unknown; y?: unknown; width?: unknown; height?: unknown; value?: unknown; fill: string; insideFill: string }) {
  const x = Number(props.x), y = Number(props.y), width = Number(props.width), height = Number(props.height);
  const value = Number(props.value);
  if (![x, y, width, height, value].every(Number.isFinite)) return null;
  const top = Math.min(y, y + height), bottom = Math.max(y, y + height);
  return (
    <text
      x={x + width / 2}
      y={value < 0 ? Math.max(top + 11, bottom - 4) : top - 4}
      textAnchor="middle"
      fontSize={10}
      fill={value < 0 ? props.insideFill : props.fill}
    >
      {formatDisplayNumber(value)}
    </text>
  );
}

export function PayoffChart({
  data,
  bars,
  className,
  printMode = false,
}: PayoffChartProps) {
  const dataKeys =
    bars?.map((b) => b.dataKey) ??
    (data.length > 0
      ? Object.keys(data[0]).filter((k) => k !== "name" && typeof data[0][k] === "number")
      : []);

  const colors = seriesColors(printMode);
  const barConfig = dataKeys.map((key, i) => ({
    dataKey: key,
    color: bars?.find((b) => b.dataKey === key)?.color ?? colors[i % colors.length],
    name: bars?.find((b) => b.dataKey === key)?.name ?? key,
  }));

  const theme = chartTheme(printMode);
  // Recharts drops labels that don't fit; on screen a few long ones wrap instead
  const wrapLabels = !printMode && data.length <= 6 && data.some((d) => String(d.name).length > 16);

  if (data.length === 0) {
    const EmptyWrapper = printMode ? "div" : GlassCard;
    const emptyStyle = printMode ? { backgroundColor: "#f9fafb", border: `1px solid ${PRINT_COLORS.border}`, borderRadius: "0.75rem" } : undefined;
    return (
      <EmptyWrapper className={cn("p-6 flex items-center justify-center min-h-[200px]", className)} style={emptyStyle}>
        <p className={cn("text-sm", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>No chart data</p>
      </EmptyWrapper>
    );
  }

  const ChartWrapper = printMode ? "div" : GlassCard;
  const chartWrapperStyle = printMode ? { backgroundColor: "#f9fafb", border: `1px solid ${PRINT_COLORS.border}`, borderRadius: "0.75rem" } : undefined;

  return (
    <ChartWrapper className={cn("p-4", className)} style={chartWrapperStyle}>
      <ResponsiveContainer width="100%" height={wrapLabels ? 320 : 280}>
        <BarChart data={data} margin={{ top: 20, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={theme.grid} />
          <XAxis
            dataKey="name"
            tick={{ fill: theme.tick, fontSize: 12, ...(wrapLabels && { width: 72 }) }}
            {...(wrapLabels && { interval: 0, height: 64 })}
            stroke={theme.axis}
          />
          {/* Always include 0: otherwise a bar of -50 is drawn as a stub hanging from -48 */}
          <YAxis
            tick={{ fill: theme.tick, fontSize: 12 }}
            stroke={theme.axis}
            domain={[(min: number) => Math.min(0, min), (max: number) => Math.max(0, max)]}
            tickFormatter={(v: number) => formatDisplayNumber(v)}
          />
          <ReferenceLine y={0} stroke={theme.axis} />
          <Tooltip
            contentStyle={{
              backgroundColor: theme.tooltipBg,
              border: `1px solid ${theme.tooltipBorder}`,
              borderRadius: "8px",
              fontSize: 12,
            }}
            labelStyle={{ color: theme.tooltipLabel }}
            itemStyle={{ color: theme.tooltipItem }}
            formatter={(value: number | undefined, name: string | undefined) => [
              value != null ? formatDisplayNumber(value) : "n/a",
              name ?? "Payoff",
            ]}
            labelFormatter={(label) => `${label}`}
          />
          <Legend
            wrapperStyle={{ fontSize: 12 }}
            formatter={(value) => <span style={{ color: theme.tick }}>{value}</span>}
          />
          {barConfig.map(({ dataKey, color, name }) => (
            <Bar
              key={dataKey}
              dataKey={dataKey}
              fill={color}
              name={name ?? dataKey}
              radius={[4, 4, 0, 0]}
              // Printed charts are drawn at once: a PDF made during the animation would have no bars
              isAnimationActive={!printMode}
            >
              {/* Every bar carries its value, so a payoff of 0 reads as 0 rather than a missing bar */}
              {data.length * barConfig.length <= 24 && (
                <LabelList dataKey={dataKey} content={(props) => <BarValueLabel {...props} fill={theme.tick} insideFill={printMode ? "#f4f4f5" : SCREEN_CHART.onFill} />} />
              )}
            </Bar>
          ))}
        </BarChart>
      </ResponsiveContainer>
    </ChartWrapper>
  );
}
