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
} from "recharts";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import { formatDisplayNumber } from "@/lib/format-display-number";

interface PayoffChartProps {
  data: Array<{ name: string; [key: string]: string | number }>;
  bars?: Array<{ dataKey: string; color: string; name?: string }>;
  className?: string;
}

const DEFAULT_COLORS = ["#3b82f6", "#22c55e", "#f59e0b", "#ef4444", "#a855f7"];

export function PayoffChart({
  data,
  bars,
  className,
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

  if (data.length === 0) {
    return (
      <GlassCard className={cn("p-6 flex items-center justify-center min-h-[200px]", className)}>
        <p className="text-sm text-foreground-muted">No chart data</p>
      </GlassCard>
    );
  }

  return (
    <GlassCard className={cn("p-4", className)}>
      <ResponsiveContainer width="100%" height={280}>
        <BarChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
          <XAxis
            dataKey="name"
            tick={{ fill: "#a1a1aa", fontSize: 12 }}
            stroke="#52525b"
          />
          <YAxis
            tick={{ fill: "#a1a1aa", fontSize: 12 }}
            stroke="#52525b"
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
            formatter={(value: number | undefined, name: string | undefined) => [
              value != null ? formatDisplayNumber(value) : "n/a",
              name ?? "Payoff",
            ]}
            labelFormatter={(label) => `${label}`}
          />
          <Legend
            wrapperStyle={{ fontSize: 12 }}
            formatter={(value) => <span style={{ color: "#a1a1aa" }}>{value}</span>}
          />
          {barConfig.map(({ dataKey, color, name }) => (
            <Bar
              key={dataKey}
              dataKey={dataKey}
              fill={color}
              name={name ?? dataKey}
              radius={[4, 4, 0, 0]}
            />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </GlassCard>
  );
}
