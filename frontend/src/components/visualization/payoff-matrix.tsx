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

  return (
    <GlassCard className={cn("p-4 overflow-x-auto", className)}>
      {/* Multi-player slice selector */}
      {hasExtraPlayers && (
        <div className="mb-4 space-y-2">
          <p className="text-xs font-medium text-foreground-muted uppercase tracking-wider">
            Showing 2-player slice — fix other players&apos; strategies:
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

      <div className="min-w-[280px]">
        {/* Column header */}
        <div className="text-center mb-1">
          <span className="text-xs font-medium text-foreground-muted">{player2Label}</span>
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

                // Collect all numeric payoffs
                const payoffEntries = Object.entries(cell).filter(
                  ([, v]) => typeof v === "number"
                );

                return (
                  <div
                    key={j}
                    className={cn(
                      "border rounded-md p-2 min-h-[52px] flex flex-col justify-center transition-colors cursor-default",
                      isEq
                        ? "border-primary bg-primary/10"
                        : "border-zinc-700/50 bg-zinc-800/40 hover:bg-zinc-800/70",
                      isHovered && "ring-1 ring-primary/50"
                    )}
                    onMouseEnter={() =>
                      setHovered({ row: i, col: j, data: cell })
                    }
                    onMouseLeave={() => setHovered(null)}
                  >
                    <span className="text-xs text-foreground">
                      {typeof cell.p1 === "number" && (
                        <span
                          className={isEq ? "text-primary font-medium" : ""}
                        >
                          {cell.p1}
                        </span>
                      )}
                      {typeof cell.p1 === "number" &&
                        typeof cell.p2 === "number" &&
                        ", "}
                      {typeof cell.p2 === "number" && (
                        <span
                          className={isEq ? "text-primary font-medium" : ""}
                        >
                          {cell.p2}
                        </span>
                      )}
                      {/* Show all extra payoffs if present */}
                      {payoffEntries
                        .filter(([k]) => k !== "p1" && k !== "p2")
                        .map(([k, v], idx) => (
                          <span key={k}>
                            {(typeof cell.p1 === "number" || typeof cell.p2 === "number" || idx > 0) && ", "}
                            <span className={isEq ? "text-primary font-medium" : ""}>
                              {v}
                            </span>
                          </span>
                        ))}
                      {payoffEntries.length === 0 && (
                        <span className="text-foreground-muted">—</span>
                      )}
                    </span>
                    {isEq && (
                      <span className="text-[10px] text-primary mt-0.5">
                        Equilibrium
                      </span>
                    )}
                  </div>
                );
              })}
            </React.Fragment>
          ))}
        </div>
      </div>

      {/* Hover details */}
      {hovered && (
        <div className="mt-3 p-2 rounded-md bg-background-elevated text-xs text-foreground-muted">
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
      )}
    </GlassCard>
  );
}
