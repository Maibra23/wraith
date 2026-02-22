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
}

export function StrategyTimeline({
  rounds,
  players,
  metric = "Payoff",
  className,
}: StrategyTimelineProps) {
  if (rounds.length === 0) {
    return (
      <GlassCard className={cn("p-8 text-center text-sm text-foreground-muted", className)}>
        No timeline data available.
      </GlassCard>
    );
  }

  return (
    <GlassCard className={cn("p-4", className)}>
      <ResponsiveContainer width="100%" height={300}>
        <LineChart data={rounds} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
          <XAxis
            dataKey="round"
            tick={{ fill: "#a1a1aa", fontSize: 11 }}
            stroke="#52525b"
            label={{ value: "Round", position: "insideBottom", offset: -4, fill: "#a1a1aa", fontSize: 11 }}
          />
          <YAxis
            tick={{ fill: "#a1a1aa", fontSize: 11 }}
            stroke="#52525b"
            label={{ value: metric, angle: -90, position: "insideLeft", fill: "#a1a1aa", fontSize: 11 }}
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
              name ?? "Player",
            ]}
            labelFormatter={(v) => `Round ${v}`}
          />
          <Legend
            wrapperStyle={{ fontSize: 12 }}
            formatter={(value) => <span style={{ color: "#a1a1aa" }}>{value}</span>}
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
    </GlassCard>
  );
}
