"use client";

import * as React from "react";
import { cn } from "@/lib/utils";
import { bestResponses, moveArrows, type Cell } from "@/lib/best-responses";
import { formatDisplayNumber } from "@/lib/format-display-number";

export interface PayoffBoardProps {
  rows: string[];
  cols: string[];
  cells: Cell[][];
  /** Every cell the backend marks, with what it is. */
  marks?: { row: number; col: number; label: string }[];
  player1Label: string;
  player2Label: string;
  /** Three or more players: what the others are held at in this table. */
  extraPlayers?: { id: string; name: string; fixed_action: string }[];
  /** Pulse the marked cells, used when the verdict is hovered. */
  pulse?: boolean;
}

const A = "var(--player-a)";
const B = "var(--player-b)";

export type PlayerSide = "a" | "b" | "c" | "other";

const TOKENS: Record<PlayerSide, string> = {
  a: "rounded-full bg-player-a",
  b: "bg-player-b",
  c: "bg-player-c [clip-path:polygon(50%_0,100%_100%,0_100%)]",
  other: "bg-foreground-muted [clip-path:polygon(50%_0,100%_50%,50%_100%,0_50%)]",
};

/**
 * Circle for the first (row) player, square for the second (column) player, triangle for a third
 * and a grey diamond for any further one, so colour is never the only sign.
 */
export function PlayerToken({ player, className }: { player: PlayerSide; className?: string }) {
  return <span aria-hidden="true" className={cn("mr-2 inline-block h-3 w-3 shrink-0", TOKENS[player], className)} />;
}

/**
 * The payoff table as a board. Any size works: 2x2 games get large cells and best
 * response arrows, bigger tables get smaller cells, underlines only, and scroll
 * sideways inside their own frame.
 */
export function PayoffBoard({ rows, cols, cells, marks = [], player1Label, player2Label, extraPlayers, pulse }: PayoffBoardProps) {
  const best = React.useMemo(() => bestResponses(cells), [cells]);
  const arrows = React.useMemo(() => moveArrows(cells), [cells]);
  const small = rows.length > 2 || cols.length > 2;
  const markAt = (i: number, j: number) => marks.filter((m) => m.row === i && m.col === j);

  return (
    <figure className="mx-auto w-full max-w-[860px]">
      <div className="overflow-x-auto px-2 py-2">
        <table
          className={cn(
            "mx-auto -mt-[var(--gap)] border-separate [border-spacing:var(--gap)]",
            small ? "[--gap:10px]" : "[--gap:20px] sm:[--gap:34px]",
          )}
        >
          <caption className="sr-only">
            Payoffs for {player1Label} (rows) and {player2Label} (columns). Each cell lists {player1Label} first.
          </caption>
          {/* One row group: a separate thead would double the gap above the first row */}
          <tbody>
            <tr>
              <td />
              {cols.map((c) => (
                <th key={c} scope="col" className="max-w-[220px] px-1 align-bottom text-sm font-semibold sm:text-base" style={{ color: B }}>
                  <PlayerToken player="b" />
                  {player2Label}: {c}
                </th>
              ))}
            </tr>
            {rows.map((r, i) => (
              <tr key={r}>
                <th scope="row" className="max-w-[180px] text-left text-sm font-semibold sm:text-base" style={{ color: A }}>
                  <PlayerToken player="a" />
                  {player1Label}: {r}
                </th>
                {cols.map((c, j) => {
                  const cell = cells[i]?.[j] ?? {};
                  const labels = markAt(i, j);
                  const down = i === 0 ? arrows.find((a) => a.player === "p1" && a.lane === j) : undefined;
                  const across = j === 0 ? arrows.find((a) => a.player === "p2" && a.lane === i) : undefined;
                  return (
                    <td
                      key={c}
                      className={cn(
                        "relative rounded-[14px] border bg-[var(--cell)] text-center",
                        small ? "h-24 min-w-[120px] px-3" : "h-28 min-w-[104px] px-2 sm:h-40 sm:min-w-[210px] sm:px-4",
                        labels.length ? "border-2 border-foreground" : "border-[var(--line)]",
                        labels.length && pulse && "motion-safe:animate-pulse",
                      )}
                    >
                      <span className={cn("whitespace-nowrap font-mono font-medium tabular-nums", small ? "text-xl" : "text-2xl leading-none sm:text-[40px]")}>
                        <span className={cn(best.p1[i]?.[j] && "underline decoration-2 underline-offset-8")} style={{ color: A }}>
                          {cell.p1 === undefined ? "–" : formatDisplayNumber(cell.p1)}
                        </span>
                        <span className="text-foreground-muted"> , </span>
                        <span className={cn(best.p2[i]?.[j] && "underline decoration-2 underline-offset-8")} style={{ color: B }}>
                          {cell.p2 === undefined ? "–" : formatDisplayNumber(cell.p2)}
                        </span>
                      </span>
                      {labels.map((m) => (
                        <span key={m.label} className="mt-3 block text-sm font-semibold text-foreground">
                          {m.label}
                        </span>
                      ))}
                      {down && <MoveArrow colour={A} rotate={down.forward ? 90 : -90} className="left-1/2 top-full -translate-x-1/2" />}
                      {across && <MoveArrow colour={B} rotate={across.forward ? 0 : 180} className="left-full top-1/2 -translate-y-1/2" />}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <figcaption className="mt-2 text-center text-sm text-foreground-muted">
        Underlined payoffs are each side&apos;s best response.
        {extraPlayers?.length ? ` Shown with ${extraPlayers.map((p) => `${p.name} at ${p.fixed_action}`).join(", ")}.` : ""}
      </figcaption>
    </figure>
  );
}

function MoveArrow({ colour, rotate, className }: { colour: string; rotate: number; className: string }) {
  return (
    <svg viewBox="0 0 34 34" className={cn("absolute z-10 h-[var(--gap)] w-[var(--gap)]", className)} aria-hidden="true" data-testid="move-arrow">
      <g transform={`rotate(${rotate} 17 17)`} stroke={colour} fill={colour}>
        <path d="M5 17H24" strokeWidth="2.5" fill="none" />
        <path d="M22 11 30 17 22 23Z" stroke="none" />
      </g>
    </svg>
  );
}
