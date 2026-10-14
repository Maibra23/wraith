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
import { formatDisplayNumber } from "@/lib/format-display-number";
import { PRINT_COLORS } from "@/lib/export/print-styles";

interface PayoffChartProps {
  data: Array<{ name: string; [key: string]: string | number }>;
  bars?: Array<{ dataKey: string; color: string; name?: string }>;
  className?: string;
  printMode?: boolean;
}

/** Value above a bar; inside the end of a negative bar (below it would collide with the axis labels). */
function BarValueLabel(props: { x?: unknown; y?: unknown; width?: unknown; height?: unknown; value?: unknown; fill: string }) {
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
      fill={value < 0 ? "#f4f4f5" : props.fill}
    >
      {formatDisplayNumber(value)}
    </text>
  );
}

const DEFAULT_COLORS = ["#3b82f6", "#22c55e", "#f59e0b", "#ef4444", "#a855f7"];

const GRID_STROKE_DARK = "#27272a";
const AXIS_STROKE_DARK = "#52525b";
const TICK_FILL_DARK = "#a1a1aa";
const TOOLTIP_BG_DARK = "#27272a";
const TOOLTIP_BORDER_DARK = "#3f3f46";
const TOOLTIP_LABEL_DARK = "#fafafa";
const TOOLTIP_ITEM_DARK = "#e4e4e7";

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

  const barConfig = dataKeys.map((key, i) => ({
    dataKey: key,
    color: bars?.find((b) => b.dataKey === key)?.color ?? DEFAULT_COLORS[i % DEFAULT_COLORS.length],
    name: bars?.find((b) => b.dataKey === key)?.name ?? key,
  }));

  const gridStroke = printMode ? PRINT_COLORS.border : GRID_STROKE_DARK;
  const axisStroke = printMode ? PRINT_COLORS.border : AXIS_STROKE_DARK;
  const tickFill = printMode ? PRINT_COLORS.text.primary : TICK_FILL_DARK;
  const tooltipBg = printMode ? PRINT_COLORS.background : TOOLTIP_BG_DARK;
  const tooltipBorder = printMode ? PRINT_COLORS.border : TOOLTIP_BORDER_DARK;
  const tooltipLabel = printMode ? PRINT_COLORS.text.primary : TOOLTIP_LABEL_DARK;
  const tooltipItem = printMode ? PRINT_COLORS.text.secondary : TOOLTIP_ITEM_DARK;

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
      <ResponsiveContainer width="100%" height={280}>
        <BarChart data={data} margin={{ top: 20, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} />
          <XAxis
            dataKey="name"
            tick={{ fill: tickFill, fontSize: 12 }}
            stroke={axisStroke}
          />
          {/* Always include 0: otherwise a bar of -50 is drawn as a stub hanging from -48 */}
          <YAxis
            tick={{ fill: tickFill, fontSize: 12 }}
            stroke={axisStroke}
            domain={[(min: number) => Math.min(0, min), (max: number) => Math.max(0, max)]}
            tickFormatter={(v: number) => formatDisplayNumber(v)}
          />
          <ReferenceLine y={0} stroke={axisStroke} />
          <Tooltip
            contentStyle={{
              backgroundColor: tooltipBg,
              border: `1px solid ${tooltipBorder}`,
              borderRadius: "8px",
              fontSize: 12,
            }}
            labelStyle={{ color: tooltipLabel }}
            itemStyle={{ color: tooltipItem }}
            formatter={(value: number | undefined, name: string | undefined) => [
              value != null ? formatDisplayNumber(value) : "n/a",
              name ?? "Payoff",
            ]}
            labelFormatter={(label) => `${label}`}
          />
          <Legend
            wrapperStyle={{ fontSize: 12 }}
            formatter={(value) => <span style={{ color: tickFill }}>{value}</span>}
          />
          {barConfig.map(({ dataKey, color, name }) => (
            <Bar
              key={dataKey}
              dataKey={dataKey}
              fill={color}
              name={name ?? dataKey}
              radius={[4, 4, 0, 0]}
            >
              {/* Every bar carries its value, so a payoff of 0 reads as 0 rather than a missing bar */}
              {data.length * barConfig.length <= 24 && (
                <LabelList dataKey={dataKey} content={(props) => <BarValueLabel {...props} fill={tickFill} />} />
              )}
            </Bar>
          ))}
        </BarChart>
      </ResponsiveContainer>
    </ChartWrapper>
  );
}
