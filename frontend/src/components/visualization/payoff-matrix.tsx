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

interface PayoffMatrixProps {
  rows: string[];
  cols: string[];
  cells: Array<Array<CellData>>;
  equilibrium?: EquilibriumResult | null;
  player1Label?: string;
  player2Label?: string;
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
  className,
}: PayoffMatrixProps) {
  const [hovered, setHovered] = React.useState<{
    row: number;
    col: number;
    data: CellData;
  } | null>(null);

  return (
    <GlassCard className={cn("p-4 overflow-x-auto", className)}>
      <div className="min-w-[280px]">
        <div className="grid gap-1 text-center" style={{ gridTemplateColumns: `auto repeat(${cols.length}, 1fr)` }}>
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
                    onMouseEnter={() => setHovered({ row: i, col: j, data: cell })}
                    onMouseLeave={() => setHovered(null)}
                  >
                    <span className="text-xs text-foreground">
                      {typeof cell.p1 === "number" && (
                        <span className={isEq ? "text-primary font-medium" : ""}>
                          {player1Label}: {cell.p1}
                        </span>
                      )}
                      {typeof cell.p1 === "number" && typeof cell.p2 === "number" && " · "}
                      {typeof cell.p2 === "number" && (
                        <span className={isEq ? "text-primary font-medium" : ""}>
                          {player2Label}: {cell.p2}
                        </span>
                      )}
                      {!cell.p1 && !cell.p2 && Object.keys(cell).length > 0 && (
                        <span className="text-foreground-muted">
                          {JSON.stringify(cell)}
                        </span>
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
      {hovered && (
        <div className="mt-3 p-2 rounded-md bg-background-elevated text-xs text-foreground-muted">
          <span className="font-medium text-foreground">Hover details: </span>
          {Object.entries(hovered.data).map(([k, v]) =>
            typeof v === "number" ? `${k}: ${v}` : null
          ).filter(Boolean).join(", ")}
        </div>
      )}
    </GlassCard>
  );
}
