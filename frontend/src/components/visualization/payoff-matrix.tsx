"use client";

import * as React from "react";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import { PRINT_COLORS } from "@/lib/export/print-styles";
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

/** A cell the backend marks, with what it is (e.g. "Equilibrium", "One-round equilibrium"). */
export interface MatrixMark {
  row: number;
  col: number;
  label: string;
}

interface PayoffMatrixProps {
  /** Cells to mark; when present these replace matching the single equilibrium strategy. */
  marks?: MatrixMark[];
  rows: string[];
  cols: string[];
  cells: Array<Array<CellData>>;
  equilibrium?: EquilibriumResult | null;
  /** When set and equal to equilibrium, the equilibrium cell pulses (e.g. from recommendation hover) */
  pulseEquilibrium?: EquilibriumResult | null;
  player1Id?: string;
  player2Id?: string;
  player1Label?: string;
  player2Label?: string;
  extraPlayers?: ExtraPlayer[];
  className?: string;
  /** When true, use print-optimized (white background) styling. */
  printMode?: boolean;
}

/**
 * Validate that player IDs match equilibrium strategy keys.
 * Returns true if IDs are valid and present in equilibrium, false otherwise.
 */
function validatePlayerIds(
  equilibrium: EquilibriumResult | null | undefined,
  player1Id?: string,
  player2Id?: string,
): boolean {
  if (!equilibrium?.strategies || !player1Id || !player2Id) return false;
  const strategyKeys = Object.keys(equilibrium.strategies);
  return strategyKeys.includes(player1Id) && strategyKeys.includes(player2Id);
}

function isEquilibriumCell(
  equilibrium: EquilibriumResult | null | undefined,
  rowIndex: number,
  colIndex: number,
  rows: string[],
  cols: string[],
  player1Id?: string,
  player2Id?: string,
): boolean {
  if (!equilibrium?.strategies) return false;
  const rowStrategy = rows[rowIndex];
  const colStrategy = cols[colIndex];

  // Ordered matching: use player IDs to look up the correct strategy per axis.
  // Rows always correspond to player 1, cols to player 2.
  // Only use this path if player IDs are validated against equilibrium keys.
  if (player1Id && player2Id && validatePlayerIds(equilibrium, player1Id, player2Id)) {
    const p1Eq = equilibrium.strategies[player1Id];
    const p2Eq = equilibrium.strategies[player2Id];
    return rowStrategy === p1Eq && colStrategy === p2Eq;
  }

  // Fallback when player IDs aren't available or don't match equilibrium keys:
  // Try matching by strategy values against row/col strategies.
  // This handles cases where backend sends different player ID formats.
  const entries = Object.entries(equilibrium.strategies);
  if (entries.length >= 2) {
    // Try to find which equilibrium strategy matches which axis
    // by checking if the strategy value exists in rows (player1) or cols (player2)
    const p1Match = entries.find(([, strat]) => rows.includes(strat));
    const p2Match = entries.find(([, strat]) => cols.includes(strat));

    if (p1Match && p2Match && p1Match !== p2Match) {
      // Found distinct matches for each axis
      return rowStrategy === p1Match[1] && colStrategy === p2Match[1];
    }

    // Last resort: use insertion order (less reliable)
    const [, s1] = entries[0];
    const [, s2] = entries[1];
    // Try both orderings since object property order may vary
    return (rowStrategy === s1 && colStrategy === s2) ||
           (rowStrategy === s2 && colStrategy === s1);
  }
  if (entries.length === 1) {
    // Single strategy (shouldn't happen in 2-player games, but handle gracefully)
    return rowStrategy === entries[0][1] && colStrategy === entries[0][1];
  }
  return false;
}

/** Marks for older results, where the backend did not list the equilibrium cells itself. */
export function equilibriumMarks(
  equilibrium: EquilibriumResult | null | undefined,
  rows: string[],
  cols: string[],
  player1Id?: string,
  player2Id?: string,
): MatrixMark[] {
  return rows.flatMap((_, row) =>
    cols.flatMap((_, col) =>
      isEquilibriumCell(equilibrium, row, col, rows, cols, player1Id, player2Id)
        ? [{ row, col, label: "Equilibrium" }]
        : []
    )
  );
}

/** Get payoff at the equilibrium cell for deviation comparison. */
function getEquilibriumCellPayoffs(
  equilibrium: EquilibriumResult | null | undefined,
  rows: string[],
  cols: string[],
  cells: Array<Array<CellData>>,
  player1Id?: string,
  player2Id?: string,
): { p1: number; p2: number } | null {
  if (!equilibrium?.strategies) return null;
  for (let i = 0; i < rows.length; i++) {
    for (let j = 0; j < cols.length; j++) {
      if (isEquilibriumCell(equilibrium, i, j, rows, cols, player1Id, player2Id)) {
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
  marks,
  rows,
  cols,
  cells,
  equilibrium,
  pulseEquilibrium,
  player1Id,
  player2Id,
  player1Label = "Player 1",
  player2Label = "Player 2",
  extraPlayers,
  className,
  printMode = false,
}: PayoffMatrixProps) {
  const isPulsing = pulseEquilibrium != null && equilibrium != null && pulseEquilibrium === equilibrium;
  const [hovered, setHovered] = React.useState<{
    row: number;
    col: number;
    data: CellData;
  } | null>(null);

  const hasExtraPlayers = extraPlayers && extraPlayers.length > 0;
  const hasMarks = Array.isArray(marks);
  const markAt = React.useCallback(
    (i: number, j: number): MatrixMark | undefined => marks?.find((m) => m.row === i && m.col === j),
    [marks]
  );
  const isMarkedCell = React.useCallback(
    (i: number, j: number) =>
      hasMarks ? !!markAt(i, j) : isEquilibriumCell(equilibrium ?? null, i, j, rows, cols, player1Id, player2Id),
    [hasMarks, markAt, equilibrium, rows, cols, player1Id, player2Id]
  );
  // Deltas are shown against the first marked cell (the predicted outcome)
  const eqPayoffs = React.useMemo(() => {
    if (hasMarks) {
      const first = marks!.find((m) => m.label !== "Sustained by repetition") ?? marks![0];
      if (!first) return null;
      const cell = cells[first.row]?.[first.col];
      return cell ? { p1: typeof cell.p1 === "number" ? cell.p1 : 0, p2: typeof cell.p2 === "number" ? cell.p2 : 0 } : null;
    }
    return getEquilibriumCellPayoffs(equilibrium ?? null, rows, cols, cells, player1Id, player2Id);
  }, [hasMarks, marks, equilibrium, rows, cols, cells, player1Id, player2Id]);
  const multipleMarks = (marks?.length ?? 0) > 1;

  const wrapperClassName = cn("w-full max-w-full p-4 overflow-x-auto", className);
  const Wrapper = printMode ? "div" : GlassCard;
  const wrapperStyle = printMode ? { backgroundColor: "#f9fafb", border: `1px solid ${PRINT_COLORS.border}`, borderRadius: "0.75rem" } : undefined;

  return (
    <Wrapper className={wrapperClassName} style={wrapperStyle}>
      {/* Multi-player context note */}
      {hasExtraPlayers && (
        <div
          className={cn("mb-3 rounded-md border px-3 py-2.5 space-y-1", !printMode && "border-warning/30 bg-warning/10")}
          style={printMode ? { borderColor: PRINT_COLORS.accent.warning, backgroundColor: "#fef3c7" } : undefined}
        >
          <p className={cn("text-xs font-medium", !printMode && "text-warning")} style={printMode ? { color: PRINT_COLORS.accent.warning } : undefined}>
            Multi-player game: Showing 2-player slice
          </p>
          <p className="text-xs text-foreground-muted">
            This matrix shows payoffs when <span className="font-medium text-foreground">{player1Label}</span> and{" "}
            <span className="font-medium text-foreground">{player2Label}</span> vary their strategies, while other players
            hold fixed positions:
            {extraPlayers.map((ep, idx) => (
              <span key={ep.id} className="ml-1">
                <span className="font-medium text-foreground">{ep.name}</span>
                {" → "}
                <span className="font-medium text-primary">{ep.fixed_action}</span>
                {idx < extraPlayers.length - 1 ? "," : "."}
              </span>
            ))}
          </p>
          <p className="text-[10px] text-foreground-muted/70 italic">
            The full game has {2 + extraPlayers.length} players. Results may differ under other fixed strategies.
          </p>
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
            gridTemplateColumns: `auto auto repeat(${cols.length}, minmax(0, 1fr))`,
            maxWidth: "100%",
          }}
        >
          {/* Row 0: Player 2 label spanning above column strategies */}
          <div className="col-span-2" /> {/* Empty space for Player 1 label area */}
          <div
            className={cn("text-xs font-medium py-1", !printMode && "text-player-b")}
            style={{ gridColumn: `span ${cols.length}`, ...(printMode ? { color: PRINT_COLORS.text.primary } : {}) }}
          >
            {player2Label}
          </div>

          {/* Row 1: Empty + empty + column strategy headers */}
          <div /> {/* Player 1 label row space */}
          <div /> {/* Row label space */}
          {cols.map((col, j) => (
            <div
              key={j}
              className={cn("text-xs font-medium truncate px-1.5 py-1", !printMode && "text-player-b")}
              style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}
              title={col}
            >
              {col}
            </div>
          ))}

          {/* Data rows: Player 1 label (spanning) + row labels + cells */}
          {rows.map((rowLabel, i) => (
            <React.Fragment key={i}>
              {/* Player 1 label - only on first row, spans all rows */}
              {i === 0 && (
                <div
                  className={cn("flex items-center justify-center text-xs font-medium pr-2", !printMode && "text-player-a")}
                  style={{ gridRow: `span ${rows.length}`, ...(printMode ? { color: PRINT_COLORS.accent.primary } : {}) }}
                >
                  <span
                    style={{
                      writingMode: "vertical-rl",
                      textOrientation: "mixed",
                      transform: "rotate(180deg)",
                    }}
                  >
                    {player1Label}
                  </span>
                </div>
              )}
              {/* Row strategy label */}
              <div
                className={cn("text-xs font-medium truncate py-1.5 pr-2 flex items-center justify-end", !printMode && "text-player-a")}
                style={printMode ? { color: PRINT_COLORS.accent.primary } : undefined}
                title={rowLabel}
              >
                {rowLabel}
              </div>
              {cols.map((_, j) => {
                const cell = cells[i]?.[j] ?? {};
                const isEq = isMarkedCell(i, j);
                const markLabel = markAt(i, j)?.label ?? "Equilibrium";
                const isHovered =
                  hovered?.row === i && hovered?.col === j;

                const p1 = typeof cell.p1 === "number" ? cell.p1 : null;
                const p2 = typeof cell.p2 === "number" ? cell.p2 : null;
                const d1 = eqPayoffs && p1 !== null ? p1 - eqPayoffs.p1 : null;
                const d2 = eqPayoffs && p2 !== null ? p2 - eqPayoffs.p2 : null;
                const showDeviation = !multipleMarks && !isEq && (d1 !== null || d2 !== null) && (d1 !== 0 || d2 !== 0);
                const p1Val = p1 ?? 0;
                const p2Val = p2 ?? 0;
                const isPositiveVsEq = eqPayoffs && (p1Val > eqPayoffs.p1 || p2Val > eqPayoffs.p2);
                const isNegativeVsEq = eqPayoffs && !isEq && (p1Val < eqPayoffs.p1 || p2Val < eqPayoffs.p2);

                // Collect all numeric payoffs
                const payoffEntries = Object.entries(cell).filter(
                  ([, v]) => typeof v === "number"
                );

                const cellStyle = printMode
                  ? {
                      borderColor: PRINT_COLORS.border,
                      backgroundColor: isEq ? "#eff6ff" : isPositiveVsEq ? "#d1fae5" : "#f3f4f6",
                      ...(isEq && { boxShadow: `0 0 0 2px ${PRINT_COLORS.accent.primary}` }),
                    }
                  : undefined;
                return (
                  <div
                    key={j}
                    className={cn(
                      "border rounded-md p-2 min-h-[44px] min-w-[56px] flex flex-col justify-center transition-colors cursor-default",
                      !printMode && (isEq
                        ? "border-line-strong bg-line-strong/15 ring-2 ring-line-strong"
                        : isPositiveVsEq
                          ? "border-line-strong bg-success/10 hover:bg-success/10"
                          : isNegativeVsEq
                            ? "border-line bg-background-elevated hover:bg-background-elevated"
                            : "border-line bg-background-elevated hover:bg-background-elevated"),
                      !printMode && isHovered && !isEq && "ring-1 ring-primary/50",
                      !printMode && isEq && isPulsing && "ring-2 ring-primary/60 animate-pulse"
                    )}
                    style={cellStyle}
                    onMouseEnter={() =>
                      setHovered({ row: i, col: j, data: cell })
                    }
                    onMouseLeave={() => setHovered(null)}
                    role="gridcell"
                    aria-label={
                      isEq
                        ? `${markLabel}: ${rows[i]}, ${cols[j]}. Payoffs: ${typeof p1 === "number" ? formatDisplayNumber(p1) : "n/a"}, ${typeof p2 === "number" ? formatDisplayNumber(p2) : "n/a"}`
                        : undefined
                    }
                  >
                    <span
                      className={cn(
                        "text-xs tabular-nums",
                        !printMode && isEq && "font-semibold text-foreground",
                        !printMode && isPositiveVsEq && !isEq && "text-success",
                        !printMode && isNegativeVsEq && "text-foreground-muted"
                      )}
                      style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}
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
                      <span className={cn("text-[10px] font-medium mt-0.5 flex items-center justify-center gap-1", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
                        <Star className={cn("h-2.5 w-2.5", !printMode && "fill-foreground-muted")} style={printMode ? { color: PRINT_COLORS.accent.primary } : undefined} />
                        {markLabel}
                      </span>
                    )}
                    {showDeviation && (
                      <span className="text-[9px] text-foreground-muted mt-0.5 block">
                        vs marked cell:{" "}
                        {[
                          d1 !== null && d1 !== 0 ? `${player1Label ?? "Row"} ${d1 > 0 ? "+" : ""}${formatDisplayNumber(d1)}` : null,
                          d2 !== null && d2 !== 0 ? `${player2Label ?? "Column"} ${d2 > 0 ? "+" : ""}${formatDisplayNumber(d2)}` : null,
                        ]
                          .filter(Boolean)
                          .join(", ")}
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
        <div className={cn("mt-3 p-2.5 rounded-md text-xs space-y-1.5", !printMode && "bg-background-elevated text-foreground-muted")} style={printMode ? { backgroundColor: "#f3f4f6", color: PRINT_COLORS.text.muted } : undefined}>
          <div>
            <span className="font-medium text-foreground">
              {rows[hovered.row]} vs {cols[hovered.col]}
            </span>
            <span className="text-foreground-muted ml-1.5">
              Payoffs: {Object.entries(hovered.data)
                .filter(([, v]) => typeof v === "number")
                .map(([k, v]) => {
                  const label = k === "p1" ? player1Label : k === "p2" ? player2Label : k;
                  return `${label}: ${formatDisplayNumber(v as number)}`;
                })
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
              const isEqCell = isMarkedCell(hovered.row, hovered.col);
              if (isEqCell) {
                const label = markAt(hovered.row, hovered.col)?.label;
                return (
                  <div className="pt-1 border-t border-line text-primary font-medium">
                    {label === "Sustained by repetition"
                      ? "Stable only because the game repeats: cheating now would cost future cooperation."
                      : "An equilibrium: neither player gains by switching on their own."}
                  </div>
                );
              }
              if (multipleMarks) return null;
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
                  <div className="pt-1 border-t border-line">
                    <span className="font-medium text-foreground">Compared with the equilibrium: </span>
                    {losses.length > 0 && (
                      <span className="text-destructive">{losses.join(", ")}</span>
                    )}
                    {losses.length > 0 && gains.length > 0 && "; "}
                    {gains.length > 0 && (
                      <span className="text-success">{gains.join(", ")}</span>
                    )}

                  </div>
                );
              }
              return null;
            })()}
        </div>
      )}
    </Wrapper>
  );
}
