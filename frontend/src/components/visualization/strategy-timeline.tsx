"use client";

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import { chartTheme, seriesColors } from "@/lib/chart-colors";
import { formatDisplayNumber } from "@/lib/format-display-number";
import { PRINT_COLORS } from "@/lib/export/print-styles";

/** Dash pattern per player, so the lines differ without colour. */
const DASHES = [undefined, "7 4", "2 3", "10 3 2 3", "5 2"];

interface TimelineRound {
  round: number;
  [key: string]: number | string;
}

interface StrategyTimelineProps {
  rounds: TimelineRound[];
  players: string[];
  metric?: string;
  className?: string;
  printMode?: boolean;
}

export function StrategyTimeline({
  rounds,
  players,
  metric = "Payoff",
  className,
  printMode = false,
}: StrategyTimelineProps) {
  const theme = chartTheme(printMode);
  const colors = seriesColors(printMode);

  if (rounds.length === 0) {
    const EmptyWrap = printMode ? "div" : GlassCard;
    const emptyStyle = printMode ? { backgroundColor: "#f9fafb", border: `1px solid ${PRINT_COLORS.border}`, borderRadius: "0.75rem", color: PRINT_COLORS.text.muted } : undefined;
    return (
      <EmptyWrap className={cn("p-8 text-center text-sm", !printMode && "text-foreground-muted", className)} style={emptyStyle}>
        No timeline data available.
      </EmptyWrap>
    );
  }

  const Wrapper = printMode ? "div" : GlassCard;
  const wrapperStyle = printMode ? { backgroundColor: "#f9fafb", border: `1px solid ${PRINT_COLORS.border}`, borderRadius: "0.75rem" } : undefined;

  return (
    <Wrapper className={cn("p-4", className)} style={wrapperStyle}>
      <ResponsiveContainer width="100%" height={300}>
        <LineChart data={rounds} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={theme.grid} />
          <XAxis
            dataKey="round"
            tick={{ fill: theme.tick, fontSize: 11 }}
            stroke={theme.axis}
            label={{ value: "Round", position: "insideBottom", offset: -4, fill: theme.tick, fontSize: 11 }}
          />
          <YAxis
            tick={{ fill: theme.tick, fontSize: 11 }}
            stroke={theme.axis}
            label={{ value: metric, angle: -90, position: "insideLeft", fill: theme.tick, fontSize: 11 }}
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
            formatter={(value: number | undefined, name: string | undefined) => [
              value != null ? formatDisplayNumber(value) : "n/a",
              name ?? "Player",
            ]}
            labelFormatter={(v) => `Round ${v}`}
          />
          <Legend
            wrapperStyle={{ fontSize: 12, paddingTop: 14 }}
            formatter={(value) => <span style={{ color: theme.tick }}>{value}</span>}
          />
          {players.map((player, i) => (
            <Line
              key={player}
              type="monotone"
              dataKey={player}
              stroke={colors[i % colors.length]}
              strokeDasharray={printMode ? undefined : DASHES[i % DASHES.length]}
              strokeWidth={2}
              dot={{ r: 3, fill: colors[i % colors.length], strokeDasharray: "0" }}
              activeDot={{ r: 5 }}
              isAnimationActive={!printMode}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </Wrapper>
  );
}
