"use client";

import * as React from "react";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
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

/**
 * Detect dominated strategies.
 * A row strategy is dominated if every cell in that row has a lower p1 payoff than
 * the corresponding cell in another row. Similarly for columns with p2.
 */
function findDominatedStrategies(
  rows: string[],
  cols: string[],
  cells: Array<Array<CellData>>
): { dominatedRows: Set<number>; dominatedCols: Set<number> } {
  const dominatedRows = new Set<number>();
  const dominatedCols = new Set<number>();

  // Check rows (player 1 strategies)
  for (let i = 0; i < rows.length; i++) {
    for (let k = 0; k < rows.length; k++) {
      if (i === k) continue;
      const dominated = cols.every((_, j) => {
        const cellI = cells[i]?.[j];
        const cellK = cells[k]?.[j];
        const p1i = typeof cellI?.p1 === "number" ? cellI.p1 : null;
        const p1k = typeof cellK?.p1 === "number" ? cellK.p1 : null;
        return p1i !== null && p1k !== null && p1i < p1k;
      });
      if (dominated) dominatedRows.add(i);
    }
  }

  // Check cols (player 2 strategies)
  for (let j = 0; j < cols.length; j++) {
    for (let l = 0; l < cols.length; l++) {
      if (j === l) continue;
      const dominated = rows.every((_, i) => {
        const cellJ = cells[i]?.[j];
        const cellL = cells[i]?.[l];
        const p2j = typeof cellJ?.p2 === "number" ? cellJ.p2 : null;
        const p2l = typeof cellL?.p2 === "number" ? cellL.p2 : null;
        return p2j !== null && p2l !== null && p2j < p2l;
      });
      if (dominated) dominatedCols.add(j);
    }
  }

  return { dominatedRows, dominatedCols };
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
  const { dominatedRows, dominatedCols } = React.useMemo(
    () => findDominatedStrategies(rows, cols, cells),
    [rows, cols, cells]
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

      <div
        className="w-full min-w-[280px] max-w-full"
        role="grid"
        aria-label={`Payoff matrix: ${player1Label} rows, ${player2Label} columns. Recommended outcome marked.`}
      >
        {/* Column header */}
        <div className="text-center mb-1">
          <span className="text-xs font-medium text-foreground-muted" aria-hidden>{player2Label}</span>
        </div>
        <div
          className="grid gap-2 text-center w-full"
          style={{
            gridTemplateColumns: `auto repeat(${cols.length}, minmax(0, 1fr))`,
            maxWidth: "100%",
          }}
        >
          <div className="p-2" />
          {cols.map((col, j) => (
            <div
              key={j}
              className={cn(
                "text-xs font-medium truncate px-2",
                dominatedCols.has(j) ? "text-foreground-muted/40 line-through" : "text-foreground-muted"
              )}
              title={dominatedCols.has(j) ? `${col} (dominated — never optimal for ${player2Label})` : col}
            >
              {col}
            </div>
          ))}
          {rows.map((rowLabel, i) => (
            <React.Fragment key={i}>
              <div
                className={cn(
                  "text-xs font-medium truncate py-2 pr-2 flex items-center justify-end",
                  dominatedRows.has(i) ? "text-foreground-muted/40 line-through" : "text-foreground-muted"
                )}
                title={dominatedRows.has(i) ? `${rowLabel} (dominated — never optimal for ${player1Label})` : rowLabel}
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
                      "border rounded-lg p-3 min-h-[56px] min-w-[72px] flex flex-col justify-center transition-colors cursor-default",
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
                      <span className="text-[10px] font-medium text-primary mt-1 flex items-center gap-1">
                        <Star className="h-2.5 w-2.5 fill-primary" />
                        Best outcome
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
        <div className="mt-3 p-2.5 rounded-md bg-background-elevated text-xs text-foreground-muted space-y-1.5">
          <div>
            <span className="font-medium text-foreground">
              {rows[hovered.row]} vs {cols[hovered.col]}
            </span>
            <span className="text-foreground-muted ml-1.5">
              — Payoffs: {Object.entries(hovered.data)
                .filter(([, v]) => typeof v === "number")
                .map(([k, v]) => `${k}: ${v}`)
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
                if (d1 !== null && d1 < 0) losses.push(`${player1Label} loses ${Math.abs(d1)}`);
                if (d2 !== null && d2 < 0) losses.push(`${player2Label} loses ${Math.abs(d2)}`);
                const gains: string[] = [];
                if (d1 !== null && d1 > 0) gains.push(`${player1Label} gains ${d1}`);
                if (d2 !== null && d2 > 0) gains.push(`${player2Label} gains ${d2}`);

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
          {/* Dominance note */}
          {(dominatedRows.has(hovered.row) || dominatedCols.has(hovered.col)) && (
            <div className="pt-1 border-t border-zinc-700/50 text-amber-400/80">
              {dominatedRows.has(hovered.row) && (
                <span>{rows[hovered.row]} is a dominated strategy for {player1Label} — never optimal. </span>
              )}
              {dominatedCols.has(hovered.col) && (
                <span>{cols[hovered.col]} is a dominated strategy for {player2Label} — never optimal.</span>
              )}
            </div>
          )}
        </div>
      )}
    </GlassCard>
  );
}
