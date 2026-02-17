"use client";

import * as React from "react";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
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
    <GlassCard className={cn("p-4 overflow-x-auto", className)}>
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

      <div className="min-w-[280px]" role="grid" aria-label={`Payoff matrix: ${player1Label} rows, ${player2Label} columns. Recommended outcome marked.`}>
        {/* Column header */}
        <div className="text-center mb-1">
          <span className="text-xs font-medium text-foreground-muted" aria-hidden>{player2Label}</span>
        </div>
        <div
          className="grid gap-1 text-center"
          style={{ gridTemplateColumns: `auto repeat(${cols.length}, 1fr)` }}
        >
          <div className="p-2" />
          {cols.map((col, j) => (
            <div
              key={j}
              className="text-xs font-medium text-foreground-muted truncate px-2"
              title={col}
            >
              {col}
            </div>
          ))}
          {rows.map((rowLabel, i) => (
            <React.Fragment key={i}>
              <div
                className="text-xs font-medium text-foreground-muted truncate py-2 pr-2 flex items-center justify-end"
                title={rowLabel}
              >
                {i === 0 && (
                  <span className="mr-2 text-[10px] text-foreground-muted writing-mode-vertical hidden sm:inline">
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
                      "border rounded-lg p-2.5 min-h-[56px] flex flex-col justify-center transition-colors cursor-default",
                      isEq
                        ? "border-primary bg-primary/15"
                        : isPositiveVsEq
                          ? "border-zinc-600/60 bg-emerald-950/20 hover:bg-emerald-950/30"
                          : isNegativeVsEq
                            ? "border-zinc-700/50 bg-zinc-800/50 hover:bg-zinc-800/70"
                            : "border-zinc-700/50 bg-zinc-800/40 hover:bg-zinc-800/70",
                      isHovered && "ring-1 ring-primary/50"
                    )}
                    onMouseEnter={() =>
                      setHovered({ row: i, col: j, data: cell })
                    }
                    onMouseLeave={() => setHovered(null)}
                    role="gridcell"
                    aria-label={
                      isEq
                        ? `Recommended outcome: ${rows[i]}, ${cols[j]}. Payoffs: ${p1 ?? "n/a"}, ${p2 ?? "n/a"}`
                        : undefined
                    }
                  >
                    <span
                      className={cn(
                        "text-sm tabular-nums",
                        isEq && "font-semibold text-primary",
                        isPositiveVsEq && !isEq && "text-emerald-400/90",
                        isNegativeVsEq && "text-foreground-muted"
                      )}
                    >
                      {typeof cell.p1 === "number" && <span>{cell.p1}</span>}
                      {typeof cell.p1 === "number" &&
                        typeof cell.p2 === "number" &&
                        ", "}
                      {typeof cell.p2 === "number" && <span>{cell.p2}</span>}
                      {payoffEntries
                        .filter(([k]) => k !== "p1" && k !== "p2")
                        .map(([k, v], idx) => (
                          <span key={k}>
                            {(typeof cell.p1 === "number" || typeof cell.p2 === "number" || idx > 0) && ", "}
                            {v}
                          </span>
                        ))}
                      {payoffEntries.length === 0 && (
                        <span className="text-foreground-muted">n/a</span>
                      )}
                    </span>
                    {isEq && (
                      <span className="text-[10px] font-medium text-primary mt-1 block">
                        Recommended
                      </span>
                    )}
                    {showDeviation && (
                      <span className="text-[10px] text-foreground-muted mt-1 block">
                        Δ {[d1 !== null && d1 !== 0 ? `${d1 > 0 ? "+" : ""}${d1}` : null, d2 !== null && d2 !== 0 ? `${d2 > 0 ? "+" : ""}${d2}` : null]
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
        <div className="mt-3 p-2 rounded-md bg-background-elevated text-xs text-foreground-muted space-y-1">
          <div>
            <span className="font-medium text-foreground">
              {rows[hovered.row]} vs {cols[hovered.col]}:{" "}
            </span>
            {Object.entries(hovered.data)
              .map(([k, v]) =>
                typeof v === "number" ? `${k}: ${v}` : null
              )
              .filter(Boolean)
              .join(", ")}
          </div>
          {eqPayoffs &&
            (() => {
              const hp = hovered.data;
              const p1 = typeof hp.p1 === "number" ? hp.p1 : null;
              const p2 = typeof hp.p2 === "number" ? hp.p2 : null;
              const d1 = p1 !== null ? p1 - eqPayoffs.p1 : null;
              const d2 = p2 !== null ? p2 - eqPayoffs.p2 : null;
              if (
                (d1 !== null && d1 !== 0) ||
                (d2 !== null && d2 !== 0)
              ) {
                return (
                  <div className="pt-1 border-t border-zinc-700/50">
                    Deviation from recommended:{" "}
                    {d1 !== null && d1 !== 0 && (
                      <span>{player1Label} {d1 > 0 ? "+" : ""}{d1}</span>
                    )}
                    {d1 !== null && d1 !== 0 && d2 !== null && d2 !== 0 && "; "}
                    {d2 !== null && d2 !== 0 && (
                      <span>{player2Label} {d2 > 0 ? "+" : ""}{d2}</span>
                    )}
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
