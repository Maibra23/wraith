"use client";

import * as React from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import { formatDisplayNumber } from "@/lib/format-display-number";

const PLAYER_COLORS = ["#3b82f6", "#22c55e", "#f59e0b", "#ef4444", "#a855f7"];
const ACTION_COLORS = ["#3b82f6", "#22c55e", "#f59e0b", "#ef4444", "#a855f7", "#ec4899", "#06b6d4"];

interface PlayerMix {
  player: string;
  actions: string[];
  probabilities: number[];
}

interface StrategySimplexProps {
  mixes: PlayerMix[];
  expectedPayoffs?: Record<string, number>;
  className?: string;
}

export function StrategySimplex({
  mixes,
  expectedPayoffs,
  className,
}: StrategySimplexProps) {
  if (mixes.length === 0) {
    return (
      <GlassCard className={cn("p-8 text-center text-sm text-foreground-muted", className)}>
        No mixed strategy data available.
      </GlassCard>
    );
  }

  return (
    <GlassCard className={cn("p-4 space-y-6", className)}>
      {mixes.map((mix, playerIdx) => {
        const chartData = mix.actions.map((action, i) => ({
          action,
          probability: +(mix.probabilities[i] * 100).toFixed(1),
        }));

        return (
          <div key={mix.player}>
            <h4 className="text-sm font-medium text-foreground mb-3">
              {mix.player}
              <span className="text-foreground-muted font-normal ml-2">
                Mixed Strategy
              </span>
            </h4>

            {/* Stacked probability bar */}
            <div className="flex h-8 rounded-lg overflow-hidden mb-3">
              {mix.actions.map((action, i) => {
                const pct = mix.probabilities[i] * 100;
                if (pct < 0.5) return null;
                return (
                  <div
                    key={action}
                    className="flex items-center justify-center text-[10px] font-medium text-white transition-all"
                    style={{
                      width: `${pct}%`,
                      backgroundColor: ACTION_COLORS[i % ACTION_COLORS.length],
                      minWidth: pct > 5 ? undefined : 2,
                    }}
                    title={`${action}: ${pct.toFixed(1)}%`}
                  >
                    {pct >= 12 && `${action} ${pct.toFixed(1)}%`}
                  </div>
                );
              })}
            </div>

            {/* Breakdown chart */}
            <ResponsiveContainer width="100%" height={160}>
              <BarChart
                data={chartData}
                layout="vertical"
                margin={{ top: 0, right: 16, left: 0, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#27272a" horizontal={false} />
                <XAxis
                  type="number"
                  domain={[0, 100]}
                  tick={{ fill: "#a1a1aa", fontSize: 10 }}
                  stroke="#52525b"
                  tickFormatter={(v) => `${v}%`}
                />
                <YAxis
                  type="category"
                  dataKey="action"
                  tick={{ fill: "#a1a1aa", fontSize: 11 }}
                  stroke="#52525b"
                  width={80}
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
                    const pt = payload[0]?.payload as { action?: string; probability?: number } | undefined;
                    if (!pt) return null;
                    return (
                      <div className="rounded-lg border border-zinc-700 bg-zinc-800 px-3 py-2 text-xs shadow-lg">
                        <p className="font-medium text-zinc-200 mb-0.5">{pt.action}</p>
                        <p className="text-zinc-300">Play with {pt.probability != null ? `${pt.probability}%` : "n/a"} probability</p>
                      </div>
                    );
                  }}
                />
                <Bar dataKey="probability" radius={[0, 4, 4, 0]}>
                  {chartData.map((_, i) => (
                    <Cell
                      key={i}
                      fill={ACTION_COLORS[i % ACTION_COLORS.length]}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        );
      })}

      {/* Expected payoffs */}
      {expectedPayoffs && Object.keys(expectedPayoffs).length > 0 && (
        <div className="border-t border-zinc-800/50 pt-4">
          <h4 className="text-xs font-medium text-foreground-muted uppercase tracking-wider mb-2">
            Expected Payoffs
          </h4>
          <div className="flex flex-wrap gap-4">
            {Object.entries(expectedPayoffs).map(([player, payoff], i) => (
              <div
                key={player}
                className="flex items-center gap-2 rounded-lg border border-zinc-700/50 bg-zinc-800/40 px-3 py-1.5"
              >
                <span
                  className="w-2 h-2 rounded-full"
                  style={{ backgroundColor: PLAYER_COLORS[i % PLAYER_COLORS.length] }}
                />
                <span className="text-sm text-foreground">{player}:</span>
                <span className="text-sm font-medium text-foreground">
                  {formatDisplayNumber(payoff)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </GlassCard>
  );
}
