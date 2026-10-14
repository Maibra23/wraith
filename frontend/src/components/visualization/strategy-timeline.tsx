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
import { formatDisplayNumber } from "@/lib/format-display-number";
import { PRINT_COLORS } from "@/lib/export/print-styles";

const PLAYER_COLORS = ["#3b82f6", "#22c55e", "#f59e0b", "#ef4444", "#a855f7"];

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
  const gridStroke = printMode ? PRINT_COLORS.border : "#27272a";
  const axisStroke = printMode ? PRINT_COLORS.border : "#52525b";
  const tickFill = printMode ? PRINT_COLORS.text.primary : "#a1a1aa";
  const tooltipBg = printMode ? PRINT_COLORS.background : "#27272a";
  const tooltipBorder = printMode ? PRINT_COLORS.border : "#3f3f46";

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
          <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} />
          <XAxis
            dataKey="round"
            tick={{ fill: tickFill, fontSize: 11 }}
            stroke={axisStroke}
            label={{ value: "Round", position: "insideBottom", offset: -4, fill: tickFill, fontSize: 11 }}
          />
          <YAxis
            tick={{ fill: tickFill, fontSize: 11 }}
            stroke={axisStroke}
            label={{ value: metric, angle: -90, position: "insideLeft", fill: tickFill, fontSize: 11 }}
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
            formatter={(value: number | undefined, name: string | undefined) => [
              value != null ? formatDisplayNumber(value) : "n/a",
              name ?? "Player",
            ]}
            labelFormatter={(v) => `Round ${v}`}
          />
          <Legend
            wrapperStyle={{ fontSize: 12, paddingTop: 14 }}
            formatter={(value) => <span style={{ color: tickFill }}>{value}</span>}
          />
          {players.map((player, i) => (
            <Line
              key={player}
              type="monotone"
              dataKey={player}
              stroke={PLAYER_COLORS[i % PLAYER_COLORS.length]}
              strokeWidth={2}
              dot={{ r: 3, fill: PLAYER_COLORS[i % PLAYER_COLORS.length] }}
              activeDot={{ r: 5 }}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </Wrapper>
  );
}
