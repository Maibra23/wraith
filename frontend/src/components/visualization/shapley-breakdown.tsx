"use client";

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
  PieChart,
  Pie,
  Legend,
} from "recharts";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import { formatDisplayNumber, formatDisplayPercent } from "@/lib/format-display-number";

const COLORS = ["#3b82f6", "#22c55e", "#f59e0b", "#ef4444", "#a855f7", "#ec4899", "#06b6d4"];

interface ShapleyPlayer {
  player: string;
  value: number;
  percentage: number;
}

interface ShapleyBreakdownProps {
  players: ShapleyPlayer[];
  grandCoalitionValue: number;
  className?: string;
}

export function ShapleyBreakdown({
  players,
  grandCoalitionValue,
  className,
}: ShapleyBreakdownProps) {
  const allZeros =
    players.length === 0 ||
    (grandCoalitionValue === 0 && players.every((p) => p.value === 0));

  // Validate that Shapley values sum to grand coalition value
  const shapleySum = players.reduce((sum, p) => sum + p.value, 0);
  const sumDifference = Math.abs(shapleySum - grandCoalitionValue);
  // Use relative tolerance for large values, absolute tolerance for small values
  const tolerance = Math.max(0.01, grandCoalitionValue * 0.001);
  const hasSumMismatch = grandCoalitionValue > 0 && sumDifference > tolerance;

  if (players.length === 0) {
    return (
      <GlassCard className={cn("p-8 text-center text-sm text-foreground-muted", className)}>
        No Shapley value data available.
      </GlassCard>
    );
  }

  if (allZeros) {
    return (
      <GlassCard className={cn("p-8 text-center space-y-2", className)}>
        <p className="text-sm font-medium text-foreground">
          No coalition value data was extracted
        </p>
        <p className="text-sm text-foreground-muted max-w-md mx-auto">
          For cost sharing and coalition games, describe coalition values in your scenario,
          e.g. &ldquo;If all three cooperate, total value is 100&rdquo; or
          &ldquo;Maya and James together get 60, grand coalition gets 100&rdquo;.
          Use player names or IDs (player_1, player_2) in the outcome.
        </p>
      </GlassCard>
    );
  }

  const barData = players.map((p) => ({
    name: p.player,
    value: p.value,
    percentage: p.percentage,
  }));

  const pieData = players.map((p) => ({
    name: p.player,
    value: p.value,
  }));

  return (
    <GlassCard className={cn("p-4 space-y-4", className)}>
      {/* Grand coalition header */}
      <div className="flex items-center justify-between px-2">
        <span className="text-xs font-medium text-foreground-muted uppercase tracking-wider">
          Grand Coalition Value
        </span>
        <span className="text-lg font-semibold text-foreground">
          {formatDisplayNumber(grandCoalitionValue)}
        </span>
      </div>

      {/* Sum validation warning */}
      {hasSumMismatch && (
        <div className="mx-2 rounded-md bg-amber-500/10 border border-amber-500/30 px-3 py-2">
          <p className="text-xs text-amber-400">
            <span className="font-medium">Note:</span> Shapley values sum to{" "}
            {formatDisplayNumber(shapleySum)} (difference of{" "}
            {formatDisplayNumber(sumDifference)} from grand coalition value).
            This may be due to rounding or incomplete coalition data.
          </p>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Bar chart */}
        <div>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={barData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
              <XAxis
                dataKey="name"
                tick={{ fill: "#a1a1aa", fontSize: 11 }}
                stroke="#52525b"
              />
              <YAxis
                tick={{ fill: "#a1a1aa", fontSize: 11 }}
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
                content={({ active, payload }) => {
                  if (!active || !payload?.length) return null;
                  const pt = payload[0]?.payload as { name?: string; value?: number; percentage?: number } | undefined;
                  if (!pt) return null;
                  return (
                    <div className="rounded-lg border border-zinc-700 bg-zinc-800 px-3 py-2 text-xs shadow-lg">
                      <p className="font-medium text-zinc-200 mb-1">{pt.name}</p>
                      <p className="text-zinc-300">Shapley Value: {pt.value != null ? formatDisplayNumber(pt.value) : "n/a"}</p>
                      {pt.percentage != null && (
                        <p className="text-zinc-400">Share: {formatDisplayPercent(pt.percentage)}</p>
                      )}
                    </div>
                  );
                }}
              />
              <Bar dataKey="value" radius={[4, 4, 0, 0]}>
                {barData.map((_, i) => (
                  <Cell key={i} fill={COLORS[i % COLORS.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Pie chart */}
        <div>
          <ResponsiveContainer width="100%" height={240}>
            <PieChart>
              <Pie
                data={pieData}
                dataKey="value"
                nameKey="name"
                cx="50%"
                cy="50%"
                outerRadius={80}
                innerRadius={40}
                paddingAngle={2}
                label={({ name, percent }) =>
                  `${name} ${formatDisplayPercent(percent ?? 0)}`
                }
                labelLine={false}
              >
                {pieData.map((_, i) => (
                  <Cell key={i} fill={COLORS[i % COLORS.length]} />
                ))}
              </Pie>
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
                  const pt = payload[0]?.payload as { name?: string; value?: number } | undefined;
                  if (!pt) return null;
                  const total = grandCoalitionValue || 1;
                  const pct = pt.value != null ? (pt.value / total) * 100 : 0;
                  return (
                    <div className="rounded-lg border border-zinc-700 bg-zinc-800 px-3 py-2 text-xs shadow-lg">
                      <p className="font-medium text-zinc-200 mb-1">{pt.name}</p>
                      <p className="text-zinc-300">Value: {pt.value != null ? formatDisplayNumber(pt.value) : "n/a"}</p>
                      <p className="text-zinc-400">Share: {formatDisplayPercent(pct)}</p>
                    </div>
                  );
                }}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Player cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 px-1">
        {players.map((p, i) => (
          <div
            key={p.player}
            className="flex items-center gap-2 rounded-lg border border-zinc-700/50 bg-zinc-800/40 px-3 py-2"
          >
            <span
              className="w-2.5 h-2.5 rounded-full shrink-0"
              style={{ backgroundColor: COLORS[i % COLORS.length] }}
            />
            <div className="min-w-0">
              <p className="text-xs font-medium text-foreground truncate">{p.player}</p>
              <p className="text-xs text-foreground-muted">
                {formatDisplayNumber(p.value)} ({formatDisplayPercent(p.percentage)})
              </p>
            </div>
          </div>
        ))}
      </div>
    </GlassCard>
  );
}
