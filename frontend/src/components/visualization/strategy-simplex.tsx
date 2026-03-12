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
import { PRINT_COLORS } from "@/lib/export/print-styles";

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
  printMode?: boolean;
}

export function StrategySimplex({
  mixes,
  expectedPayoffs,
  className,
  printMode = false,
}: StrategySimplexProps) {
  const gridStroke = printMode ? PRINT_COLORS.border : "#27272a";
  const axisStroke = printMode ? PRINT_COLORS.border : "#52525b";
  const tickFill = printMode ? PRINT_COLORS.text.primary : "#a1a1aa";
  const tooltipBg = printMode ? PRINT_COLORS.background : "#27272a";
  const tooltipBorder = printMode ? PRINT_COLORS.border : "#3f3f46";

  if (mixes.length === 0) {
    const EmptyWrap = printMode ? "div" : GlassCard;
    const emptyStyle = printMode ? { backgroundColor: "#f9fafb", border: `1px solid ${PRINT_COLORS.border}`, borderRadius: "0.75rem", color: PRINT_COLORS.text.muted } : undefined;
    return (
      <EmptyWrap className={cn("p-8 text-center text-sm", !printMode && "text-foreground-muted", className)} style={emptyStyle}>
        No mixed strategy data available.
      </EmptyWrap>
    );
  }

  const Wrapper = printMode ? "div" : GlassCard;
  const wrapperStyle = printMode ? { backgroundColor: "#f9fafb", border: `1px solid ${PRINT_COLORS.border}`, borderRadius: "0.75rem" } : undefined;

  return (
    <Wrapper className={cn("p-4 space-y-6", className)} style={wrapperStyle}>
      {mixes.map((mix, playerIdx) => {
        const chartData = mix.actions.map((action, i) => ({
          action,
          probability: +(mix.probabilities[i] * 100).toFixed(1),
        }));

        return (
          <div key={mix.player}>
            <h4 className={cn("text-sm font-medium mb-3", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>
              {mix.player}
              <span className={cn("font-normal ml-2", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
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
                <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} horizontal={false} />
                <XAxis
                  type="number"
                  domain={[0, 100]}
                  tick={{ fill: tickFill, fontSize: 10 }}
                  stroke={axisStroke}
                  tickFormatter={(v) => `${v}%`}
                />
                <YAxis
                  type="category"
                  dataKey="action"
                  tick={{ fill: tickFill, fontSize: 11 }}
                  stroke={axisStroke}
                  width={80}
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
                  content={({ active, payload }) => {
                    if (!active || !payload?.length) return null;
                    const pt = payload[0]?.payload as { action?: string; probability?: number } | undefined;
                    if (!pt) return null;
                    return (
                      <div className={cn("rounded-lg border px-3 py-2 text-xs shadow-lg", !printMode && "border-zinc-700 bg-zinc-800")} style={printMode ? { borderColor: PRINT_COLORS.border, backgroundColor: PRINT_COLORS.background } : undefined}>
                        <p className={cn("font-medium mb-0.5", !printMode && "text-zinc-200")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{pt.action}</p>
                        <p style={printMode ? { color: PRINT_COLORS.text.secondary } : undefined}>Play with {pt.probability != null ? `${pt.probability}%` : "n/a"} probability</p>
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
        <div className={cn("border-t pt-4", !printMode && "border-zinc-800/50")} style={printMode ? { borderColor: PRINT_COLORS.border } : undefined}>
          <h4 className={cn("text-xs font-medium uppercase tracking-wider mb-2", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
            Expected Payoffs
          </h4>
          <div className="flex flex-wrap gap-4">
            {Object.entries(expectedPayoffs).map(([player, payoff], i) => (
              <div
                key={player}
                className={cn("flex items-center gap-2 rounded-lg border px-3 py-1.5", !printMode && "border-zinc-700/50 bg-zinc-800/40")}
                style={printMode ? { borderColor: PRINT_COLORS.border, backgroundColor: "#f3f4f6" } : undefined}
              >
                <span
                  className="w-2 h-2 rounded-full"
                  style={{ backgroundColor: PLAYER_COLORS[i % PLAYER_COLORS.length] }}
                />
                <span className={cn("text-sm", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>{player}:</span>
                <span className={cn("text-sm font-medium", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>
                  {formatDisplayNumber(payoff)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </Wrapper>
  );
}
