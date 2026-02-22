"use client";

import * as React from "react";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import { formatDisplayNumber } from "@/lib/format-display-number";
import { Star } from "lucide-react";
import type { EquilibriumResult } from "@/types/analysis";

interface CellData {
  p1?: number;
  p2?: number;
  [key: string]: number | undefined;
}

interface ExtraPlayer {
  id: string;
  name: string;
  actions: string[];
  fixed_action: string;
}

interface PayoffMatrixProps {
  rows: string[];
  cols: string[];
  cells: Array<Array<CellData>>;
  equilibrium?: EquilibriumResult | null;
  player1Label?: string;
  player2Label?: string;
  extraPlayers?: ExtraPlayer[];
  className?: string;
}

function isEquilibriumCell(
  equilibrium: EquilibriumResult | null | undefined,
  rowIndex: number,
  colIndex: number,
  rows: string[],
  cols: string[]
): boolean {
  if (!equilibrium?.strategies) return false;
  const strategies = Object.values(equilibrium.strategies);
  const rowStrategy = rows[rowIndex];
  const colStrategy = cols[colIndex];
  if (strategies.length >= 2) {
    const [s1, s2] = strategies;
    return (
      (rowStrategy === s1 && colStrategy === s2) ||
      (rowStrategy === s2 && colStrategy === s1)
    );
  }
  return strategies[0] === rowStrategy && strategies[0] === colStrategy;
}

/** Get payoff at the equilibrium cell for deviation comparison. */
function getEquilibriumCellPayoffs(
  equilibrium: EquilibriumResult | null | undefined,
  rows: string[],
  cols: string[],
  cells: Array<Array<CellData>>
): { p1: number; p2: number } | null {
  if (!equilibrium?.strategies) return null;
  for (let i = 0; i < rows.length; i++) {
    for (let j = 0; j < cols.length; j++) {
      if (isEquilibriumCell(equilibrium, i, j, rows, cols)) {
        const cell = cells[i]?.[j];
        const p1 = typeof cell?.p1 === "number" ? cell.p1 : 0;
        const p2 = typeof cell?.p2 === "number" ? cell.p2 : 0;
        return { p1, p2 };
      }
    }
  }
  return null;
}

export function PayoffMatrix({
  rows,
  cols,
  cells,
  equilibrium,
  player1Label = "Player 1",
  player2Label = "Player 2",
  extraPlayers,
  className,
}: PayoffMatrixProps) {
  const [hovered, setHovered] = React.useState<{
    row: number;
    col: number;
    data: CellData;
  } | null>(null);

  // Multi-player slice selector state
  const [sliceSelections, setSliceSelections] = React.useState<Record<string, string>>(() => {
    if (!extraPlayers) return {};
    return Object.fromEntries(
      extraPlayers.map((ep) => [ep.id, ep.fixed_action])
    );
  });

  const handleSliceChange = (playerId: string, action: string) => {
    setSliceSelections((prev) => ({ ...prev, [playerId]: action }));
  };

  const hasExtraPlayers = extraPlayers && extraPlayers.length > 0;
  const eqPayoffs = React.useMemo(
    () => getEquilibriumCellPayoffs(equilibrium ?? null, rows, cols, cells),
    [equilibrium, rows, cols, cells]
  );

  return (
    <GlassCard className={cn("w-full max-w-full p-4 overflow-x-auto", className)}>
      {/* Multi-player slice selector */}
      {hasExtraPlayers && (
        <div className="mb-4 space-y-2">
          <p className="text-xs font-medium text-foreground-muted uppercase tracking-wider">
            Showing 2-player slice. Fix other players&apos; strategies:
          </p>
          <div className="flex flex-wrap gap-3">
            {extraPlayers.map((ep) => (
              <div key={ep.id} className="flex items-center gap-2">
                <span className="text-xs text-foreground">{ep.name}:</span>
                <div className="flex gap-1">
                  {ep.actions.map((action) => (
                    <button
                      key={action}
                      type="button"
                      onClick={() => handleSliceChange(ep.id, action)}
                      className={cn(
                        "px-2 py-0.5 rounded text-xs transition-colors",
                        sliceSelections[ep.id] === action
                          ? "bg-primary text-white"
                          : "bg-zinc-800 text-foreground-muted hover:bg-zinc-700"
                      )}
                    >
                      {action}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div
        className="w-full min-w-[280px] max-w-full"
        role="grid"
        aria-label={`Payoff matrix: ${player1Label} rows, ${player2Label} columns. Recommended outcome marked.`}
      >
        <div
          className="grid gap-1.5 text-center w-full"
          style={{
            gridTemplateColumns: `auto repeat(${cols.length}, minmax(0, 1fr))`,
            maxWidth: "100%",
          }}
        >
          {/* Row 0: Jordan (player 2) in top-left, between left edge and its strategies; strategies in same row */}
          <div className="flex items-center justify-center py-1.5 text-xs font-medium text-amber-400">
            {player2Label}
          </div>
          {cols.map((col, j) => (
            <div
              key={j}
              className="text-xs font-medium truncate px-1.5 text-amber-400/90"
              title={col}
            >
              {col}
            </div>
          ))}
          {rows.map((rowLabel, i) => (
            <React.Fragment key={i}>
              <div
                className="text-xs font-medium truncate py-1.5 pr-1.5 flex items-center justify-end text-blue-400/90"
                title={rowLabel}
              >
                {i === 0 && (
                  <span className="mr-1.5 text-[10px] text-blue-400 hidden sm:inline" style={{ writingMode: "vertical-rl", textOrientation: "mixed" }}>
                    {player1Label}
                  </span>
                )}
                {rowLabel}
              </div>
              {cols.map((_, j) => {
                const cell = cells[i]?.[j] ?? {};
                const isEq = isEquilibriumCell(
                  equilibrium ?? null,
                  i,
                  j,
                  rows,
                  cols
                );
                const isHovered =
                  hovered?.row === i && hovered?.col === j;

                const p1 = typeof cell.p1 === "number" ? cell.p1 : null;
                const p2 = typeof cell.p2 === "number" ? cell.p2 : null;
                const d1 = eqPayoffs && p1 !== null ? p1 - eqPayoffs.p1 : null;
                const d2 = eqPayoffs && p2 !== null ? p2 - eqPayoffs.p2 : null;
                const showDeviation = !isEq && (d1 !== null || d2 !== null) && (d1 !== 0 || d2 !== 0);
                const p1Val = p1 ?? 0;
                const p2Val = p2 ?? 0;
                const isPositiveVsEq = eqPayoffs && (p1Val > eqPayoffs.p1 || p2Val > eqPayoffs.p2);
                const isNegativeVsEq = eqPayoffs && !isEq && (p1Val < eqPayoffs.p1 || p2Val < eqPayoffs.p2);

                // Collect all numeric payoffs
                const payoffEntries = Object.entries(cell).filter(
                  ([, v]) => typeof v === "number"
                );

                return (
                  <div
                    key={j}
                    className={cn(
                      "border rounded-md p-2 min-h-[44px] min-w-[56px] flex flex-col justify-center transition-colors cursor-default",
                      isEq
                        ? "border-zinc-300/60 bg-zinc-400/15 ring-2 ring-zinc-300/40 shadow-md shadow-zinc-950/50"
                        : isPositiveVsEq
                          ? "border-zinc-600/60 bg-emerald-950/20 hover:bg-emerald-950/30"
                          : isNegativeVsEq
                            ? "border-zinc-700/50 bg-zinc-800/50 hover:bg-zinc-800/70"
                            : "border-zinc-700/50 bg-zinc-800/40 hover:bg-zinc-800/70",
                      isHovered && !isEq && "ring-1 ring-primary/50"
                    )}
                    onMouseEnter={() =>
                      setHovered({ row: i, col: j, data: cell })
                    }
                    onMouseLeave={() => setHovered(null)}
                    role="gridcell"
                    aria-label={
                      isEq
                        ? `Recommended outcome: ${rows[i]}, ${cols[j]}. Payoffs: ${typeof p1 === "number" ? formatDisplayNumber(p1) : "n/a"}, ${typeof p2 === "number" ? formatDisplayNumber(p2) : "n/a"}`
                        : undefined
                    }
                  >
                    <span
                      className={cn(
                        "text-xs tabular-nums",
                        isEq && "font-semibold text-zinc-200",
                        isPositiveVsEq && !isEq && "text-emerald-400/90",
                        isNegativeVsEq && "text-foreground-muted"
                      )}
                    >
                      {typeof cell.p1 === "number" && <span>{formatDisplayNumber(cell.p1)}</span>}
                      {typeof cell.p1 === "number" &&
                        typeof cell.p2 === "number" &&
                        ", "}
                      {typeof cell.p2 === "number" && <span>{formatDisplayNumber(cell.p2)}</span>}
                      {payoffEntries
                        .filter(([k]) => k !== "p1" && k !== "p2")
                        .map(([k, v], idx) => (
                          <span key={k}>
                            {(typeof cell.p1 === "number" || typeof cell.p2 === "number" || idx > 0) && ", "}
                            {typeof v === "number" ? formatDisplayNumber(v) : v}
                          </span>
                        ))}
                      {payoffEntries.length === 0 && (
                        <span className="text-foreground-muted">n/a</span>
                      )}
                    </span>
                    {isEq && (
                      <span className="text-[10px] font-medium text-zinc-300 mt-0.5 flex items-center justify-center gap-1">
                        <Star className="h-2.5 w-2.5 fill-zinc-400" />
                        Best outcome
                      </span>
                    )}
                    {showDeviation && (
                      <span className="text-[9px] text-foreground-muted mt-0.5 block">
                        Δ {[d1 !== null && d1 !== 0 ? `${d1 > 0 ? "+" : ""}${formatDisplayNumber(d1)}` : null, d2 !== null && d2 !== 0 ? `${d2 > 0 ? "+" : ""}${formatDisplayNumber(d2)}` : null]
                          .filter(Boolean)
                          .join(", ")}{" "}
                        vs recommended
                      </span>
                    )}
                  </div>
                );
              })}
            </React.Fragment>
          ))}
        </div>
      </div>

      {/* Hover details with deviation analysis */}
      {hovered && (
        <div className="mt-3 p-2.5 rounded-md bg-background-elevated text-xs text-foreground-muted space-y-1.5">
          <div>
            <span className="font-medium text-foreground">
              {rows[hovered.row]} vs {cols[hovered.col]}
            </span>
            <span className="text-foreground-muted ml-1.5">
              Payoffs: {Object.entries(hovered.data)
                .filter(([, v]) => typeof v === "number")
                .map(([k, v]) => `${k}: ${formatDisplayNumber(v as number)}`)
                .join(", ")}
            </span>
          </div>
          {eqPayoffs &&
            (() => {
              const hp = hovered.data;
              const p1 = typeof hp.p1 === "number" ? hp.p1 : null;
              const p2 = typeof hp.p2 === "number" ? hp.p2 : null;
              const d1 = p1 !== null ? p1 - eqPayoffs.p1 : null;
              const d2 = p2 !== null ? p2 - eqPayoffs.p2 : null;
              const isEqCell = isEquilibriumCell(equilibrium ?? null, hovered.row, hovered.col, rows, cols);
              if (isEqCell) {
                return (
                  <div className="pt-1 border-t border-zinc-700/50 text-primary font-medium">
                    This is the recommended equilibrium outcome.
                  </div>
                );
              }
              if (
                (d1 !== null && d1 !== 0) ||
                (d2 !== null && d2 !== 0)
              ) {
                const losses: string[] = [];
                if (d1 !== null && d1 < 0) losses.push(`${player1Label} loses ${formatDisplayNumber(Math.abs(d1))}`);
                if (d2 !== null && d2 < 0) losses.push(`${player2Label} loses ${formatDisplayNumber(Math.abs(d2))}`);
                const gains: string[] = [];
                if (d1 !== null && d1 > 0) gains.push(`${player1Label} gains ${formatDisplayNumber(d1)}`);
                if (d2 !== null && d2 > 0) gains.push(`${player2Label} gains ${formatDisplayNumber(d2)}`);

                return (
                  <div className="pt-1 border-t border-zinc-700/50">
                    <span className="font-medium text-foreground">If you deviate here: </span>
                    {losses.length > 0 && (
                      <span className="text-red-400">{losses.join(", ")}</span>
                    )}
                    {losses.length > 0 && gains.length > 0 && "; "}
                    {gains.length > 0 && (
                      <span className="text-green-400">{gains.join(", ")}</span>
                    )}
                    <span className="text-foreground-muted"> vs the recommended outcome</span>
                  </div>
                );
              }
              return null;
            })()}
        </div>
      )}
    </GlassCard>
  );
}
