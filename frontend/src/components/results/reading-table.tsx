import * as React from "react";
import { PlayerToken, type PlayerSide } from "@/components/visualization/payoff-board";
import { cn } from "@/lib/utils";
import { possessive } from "@/lib/player-names";
import type { Reading, ReadingTable as Table } from "@/types/analysis";

const SIDES: PlayerSide[] = ["a", "b", "c"];
const SIDE_TEXT: Record<PlayerSide, string> = {
  a: "text-player-a",
  b: "text-player-b",
  c: "text-player-c",
  other: "text-foreground",
};
const sideOf = (player: number): PlayerSide => SIDES[player] ?? "other";

/** The payoff table of a reading. Results saved before it had one get it from their two-player matrix. */
export function payoffTable(reading: Reading): Table | null {
  if (reading.table) return reading.table;
  const matrix = reading.matrix;
  if (!matrix) return null;
  return {
    players: [matrix.row_player, matrix.col_player],
    rows: matrix.rows.flatMap((row, i) =>
      matrix.cols.map((col, j) => ({ choices: [row, col], entries: [matrix.cells[i][j].p1, matrix.cells[i][j].p2] }))
    ),
  };
}

/** What a number is, for a screen reader: "City's payoff for Pay and Check". */
function amountLabel(players: string[], player: number, choices: string[]): string {
  const outcome =
    choices.length === 2 ? choices.join(" and ") : choices.map((choice, i) => `${players[i]}: ${choice}`).join(", ");
  return `${possessive(players[player])} payoff for ${outcome}`;
}

function Named({ player, children }: { player: number; children: React.ReactNode }) {
  const side = sideOf(player);
  return (
    <span className={cn("[overflow-wrap:anywhere]", SIDE_TEXT[side])}>
      <PlayerToken player={side} className="token" />
      {children}
    </span>
  );
}

/** One row per outcome: what everybody chooses, then one column per player with what they get. */
export function ReadingTable({
  table,
  renderAmount,
}: {
  table: Table;
  renderAmount: (entryId: string, label: string) => React.ReactNode;
}) {
  const { players, rows } = table;
  return (
    <div className="reading-frame">
      <div className="overflow-x-auto">
        <table
          className="reading-table w-full border-collapse text-sm"
          style={{ "--players": players.length } as React.CSSProperties}
        >
          <thead className="align-bottom text-[13px]">
            <tr className="text-foreground-muted">
              <th scope="col" className="!pb-0 text-left font-normal">If they choose</th>
              <th scope="colgroup" colSpan={players.length} className="!pb-0 text-center font-normal">Each gets</th>
            </tr>
            <tr>
              <th scope="col" className="text-left font-medium">
                <div className="choices">
                  {players.map((name, i) => <Named key={i} player={i}>{name}</Named>)}
                </div>
              </th>
              {players.map((name, i) => (
                <th key={i} scope="col" className="amount font-medium">
                  <Named player={i}>{name}</Named>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, r) => (
              <tr
                key={row.entries.join()}
                className={cn("border-t", r > 0 && row.choices[0] !== rows[r - 1].choices[0] ? "border-line-strong" : "border-line")}
              >
                <th scope="row" className="text-left font-normal">
                  <div className="choices">
                    {row.choices.map((choice, i) => <Named key={i} player={i}>{choice}</Named>)}
                  </div>
                </th>
                {row.entries.map((id, i) => (
                  <td key={id} className="amount align-top">{renderAmount(id, amountLabel(players, i, row.choices))}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
