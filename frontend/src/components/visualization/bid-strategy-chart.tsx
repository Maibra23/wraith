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
}

export function BidStrategyChart({
  curvePoints,
  bidderPoints,
  xLabel = "Value",
  yLabel = "Optimal bid",
  curveType,
  className,
}: BidStrategyChartProps) {
  if (curvePoints.length === 0 && bidderPoints.length === 0) {
    return (
      <GlassCard className={cn("p-8 text-center text-sm text-foreground-muted", className)}>
        No bid strategy data available.
      </GlassCard>
    );
  }

  return (
    <GlassCard className={cn("p-4", className)}>
      <ResponsiveContainer width="100%" height={320}>
        <ComposedChart
          data={curvePoints}
          margin={{ top: 8, right: 16, left: 0, bottom: 8 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
          <XAxis
            dataKey="value"
            type="number"
            name={xLabel}
            tick={{ fill: "#a1a1aa", fontSize: 11 }}
            stroke="#52525b"
            label={{
              value: xLabel,
              position: "insideBottom",
              offset: -4,
              fill: "#a1a1aa",
              fontSize: 11,
            }}
          />
          <YAxis
            dataKey="bid"
            type="number"
            name={yLabel}
            tick={{ fill: "#a1a1aa", fontSize: 11 }}
            stroke="#52525b"
            label={{
              value: yLabel,
              angle: -90,
              position: "insideLeft",
              fill: "#a1a1aa",
              fontSize: 11,
            }}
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
              const pt = payload[0]?.payload as { value?: number; bid?: number; label?: string } | undefined;
              if (!pt) return null;
              return (
                <div className="rounded-lg border border-zinc-700 bg-zinc-800 px-3 py-2 text-xs shadow-lg">
                  {pt.label && <p className="font-medium text-zinc-200 mb-1">{pt.label}</p>}
                  <p className="text-zinc-300">{xLabel}: {pt.value != null ? formatDisplayNumber(pt.value) : "n/a"}</p>
                  <p className="text-zinc-300">{yLabel}: {pt.bid != null ? formatDisplayNumber(pt.bid) : "n/a"}</p>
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
              name={curveType === "second_price" ? "b(v) = v" : "b(v) = v×(n-1)/n"}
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
            formatter={(value) => <span style={{ color: "#a1a1aa" }}>{value}</span>}
          />
        </ComposedChart>
      </ResponsiveContainer>
      {bidderPoints.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-3 text-xs text-foreground-muted">
          {bidderPoints.map((bp) => (
            <span key={bp.label}>
              {bp.label}: value={formatDisplayNumber(bp.value)}, bid={formatDisplayNumber(bp.bid)}
            </span>
          ))}
        </div>
      )}
    </GlassCard>
  );
}
