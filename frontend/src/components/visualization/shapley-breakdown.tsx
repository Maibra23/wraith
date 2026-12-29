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
import { chartTheme, seriesColors } from "@/lib/chart-colors";
import { formatDisplayNumber, formatDisplayPercent, formatDisplayPercentFrom100 } from "@/lib/format-display-number";
import { PRINT_COLORS } from "@/lib/export/print-styles";

interface ShapleyPlayer {
  player: string;
  value: number;
  percentage: number;
}

interface ShapleyBreakdownProps {
  players: ShapleyPlayer[];
  grandCoalitionValue: number;
  /** What the total is: "Total cost", "Total value of the full group", "Total voting power" */
  totalLabel?: string;
  className?: string;
  printMode?: boolean;
}

export function ShapleyBreakdown({
  players,
  grandCoalitionValue,
  totalLabel = "Total value of the full group",
  className,
  printMode = false,
}: ShapleyBreakdownProps) {
  const allZeros =
    players.length === 0 ||
    (grandCoalitionValue === 0 && players.every((p) => p.value === 0));

  const shapleySum = players.reduce((sum, p) => sum + p.value, 0);
  const sumDifference = Math.abs(shapleySum - grandCoalitionValue);
  // Relative tolerance: displayed values are rounded, so tiny gaps are rounding, not errors
  const tolerance = Math.max(0.01, Math.abs(grandCoalitionValue) * 0.005);
  const hasSumMismatch = grandCoalitionValue > 0 && sumDifference > tolerance;

  const theme = chartTheme(printMode);
  const colors = seriesColors(printMode);

  const EmptyWrap = printMode ? "div" : GlassCard;
  const emptyStyle = printMode ? { backgroundColor: "#f9fafb", border: `1px solid ${PRINT_COLORS.border}`, borderRadius: "0.75rem", color: PRINT_COLORS.text.muted } : undefined;

  if (players.length === 0) {
    return (
      <EmptyWrap className={cn("p-8 text-center text-sm", !printMode && "text-foreground-muted", className)} style={emptyStyle}>
        No Shapley value data available.
      </EmptyWrap>
    );
  }

  if (allZeros) {
    return (
      <EmptyWrap className={cn("p-8 text-center space-y-2", className)} style={emptyStyle}>
        <p className={cn("text-sm font-medium", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>
          No coalition value data was extracted
        </p>
        <p className={cn("text-sm max-w-md mx-auto", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
          For cost sharing and coalition games, describe coalition values in your scenario,
          e.g. &ldquo;If all three cooperate, total value is 100&rdquo; or
          &ldquo;Maya and James together get 60, grand coalition gets 100&rdquo;.
          Use player names or IDs (player_1, player_2) in the outcome.
        </p>
      </EmptyWrap>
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

  const Wrapper = printMode ? "div" : GlassCard;
  const wrapperStyle = printMode ? { backgroundColor: "#f9fafb", border: `1px solid ${PRINT_COLORS.border}`, borderRadius: "0.75rem" } : undefined;

  return (
    <Wrapper className={cn("p-4 space-y-4", className)} style={wrapperStyle}>
      <div className="flex items-center justify-between px-2">
        <span className={cn("text-xs font-medium uppercase tracking-wider", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
          {totalLabel}
        </span>
        <span className={cn("text-lg font-semibold", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>
          {formatDisplayNumber(grandCoalitionValue)}
        </span>
      </div>

      {hasSumMismatch && (
        <div className={cn("mx-2 rounded-md border px-3 py-2", !printMode && "bg-warning/10 border-warning/30")} style={printMode ? { backgroundColor: "#fef3c7", borderColor: PRINT_COLORS.accent.warning } : undefined}>
          <p className={cn("text-xs", !printMode && "text-warning")} style={printMode ? { color: PRINT_COLORS.accent.warning } : undefined}>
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
              <CartesianGrid strokeDasharray="3 3" stroke={theme.grid} />
              <XAxis
                dataKey="name"
                tick={{ fill: theme.tick, fontSize: 11 }}
                stroke={theme.axis}
              />
              <YAxis
                tick={{ fill: theme.tick, fontSize: 11 }}
                stroke={theme.axis}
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
                  const pt = payload[0]?.payload as { name?: string; value?: number; percentage?: number } | undefined;
                  if (!pt) return null;
                  return (
                    <div className={cn("rounded-lg border px-3 py-2 text-xs", !printMode && "border-line bg-background-elevated")} style={printMode ? { borderColor: PRINT_COLORS.border, backgroundColor: PRINT_COLORS.background } : undefined}>
                      <p className={cn("font-medium mb-1", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{pt.name}</p>
                      <p style={printMode ? { color: PRINT_COLORS.text.secondary } : undefined}>Shapley Value: {pt.value != null ? formatDisplayNumber(pt.value) : "n/a"}</p>
                      {pt.percentage != null && (
                        <p className={cn("", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>Share: {formatDisplayPercentFrom100(pt.percentage)}</p>
                      )}
                    </div>
                  );
                }}
              />
              <Bar dataKey="value" radius={[4, 4, 0, 0]} isAnimationActive={!printMode}>
                {barData.map((_, i) => (
                  <Cell key={i} fill={colors[i % colors.length]} />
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
                // On screen the names are in the bars and the list below; here they would be cut off
                label={({ name, percent }) =>
                  printMode ? `${name} ${formatDisplayPercent(percent ?? 0)}` : formatDisplayPercent(percent ?? 0)
                }
                fontSize={printMode ? undefined : 13}
                labelLine={false}
              >
                {pieData.map((_, i) => (
                  <Cell key={i} fill={colors[i % colors.length]} />
                ))}
              </Pie>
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
                  const pt = payload[0]?.payload as { name?: string; value?: number } | undefined;
                  if (!pt) return null;
                  const total = grandCoalitionValue || 1;
                  const pct = pt.value != null ? (pt.value / total) * 100 : 0;
                  return (
                    <div className={cn("rounded-lg border px-3 py-2 text-xs", !printMode && "border-line bg-background-elevated")} style={printMode ? { borderColor: PRINT_COLORS.border, backgroundColor: PRINT_COLORS.background } : undefined}>
                      <p className={cn("font-medium mb-1", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{pt.name}</p>
                      <p style={printMode ? { color: PRINT_COLORS.text.secondary } : undefined}>Value: {pt.value != null ? formatDisplayNumber(pt.value) : "n/a"}</p>
                      <p className={cn("", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>Share: {formatDisplayPercentFrom100(pct)}</p>
                    </div>
                  );
                }}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 px-1">
        {players.map((p, i) => (
          <div
            key={p.player}
            className={cn("flex items-center gap-2 rounded-lg border px-3 py-2", !printMode && "border-line bg-background-elevated")}
            style={printMode ? { borderColor: PRINT_COLORS.border, backgroundColor: "#f3f4f6" } : undefined}
          >
            <span
              className="w-2.5 h-2.5 rounded-full shrink-0"
              style={{ backgroundColor: colors[i % colors.length] }}
            />
            <div className="min-w-0">
              <p className={cn("text-xs font-medium truncate", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{p.player}</p>
              <p className={cn("text-xs", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
                {formatDisplayNumber(p.value)} ({formatDisplayPercentFrom100(p.percentage)})
              </p>
            </div>
          </div>
        ))}
      </div>
    </Wrapper>
  );
}
