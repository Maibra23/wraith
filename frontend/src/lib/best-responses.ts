/** Best responses in a two player payoff table, computed from the numbers shown. */

export type Cell = { p1?: number; p2?: number; [key: string]: number | undefined };

export interface BestResponses {
  /** Row player's payoff in this cell is the highest in its column. */
  p1: boolean[][];
  /** Column player's payoff in this cell is the highest in its row. */
  p2: boolean[][];
}

/** Ties count as best responses for every tied cell. Missing payoffs are never best. */
export function bestResponses(cells: Cell[][]): BestResponses {
  const rows = cells.length;
  const cols = cells[0]?.length ?? 0;
  const p1 = cells.map((r) => r.map(() => false));
  const p2 = cells.map((r) => r.map(() => false));
  for (let j = 0; j < cols; j++) {
    const column = cells.map((r) => r[j]?.p1).filter((v): v is number => typeof v === "number");
    if (column.length < rows) continue;
    const top = Math.max(...column);
    for (let i = 0; i < rows; i++) p1[i][j] = cells[i][j].p1 === top;
  }
  for (let i = 0; i < rows; i++) {
    const line = cells[i].map((c) => c?.p2).filter((v): v is number => typeof v === "number");
    if (line.length < cols) continue;
    const top = Math.max(...line);
    for (let j = 0; j < cols; j++) p2[i][j] = cells[i][j].p2 === top;
  }
  return { p1, p2 };
}

export interface Arrow {
  player: "p1" | "p2";
  /** The gap: column index for p1 (vertical arrows), row index for p2 (horizontal arrows). */
  lane: number;
  /** True when the better move is the second one (down for p1, right for p2). */
  forward: boolean;
}

/** Arrows exist only for 2x2 games, and only where one move is strictly better. */
export function moveArrows(cells: Cell[][]): Arrow[] {
  if (cells.length !== 2 || cells.some((r) => r.length !== 2)) return [];
  const arrows: Arrow[] = [];
  for (let j = 0; j < 2; j++) {
    const [a, b] = [cells[0][j].p1, cells[1][j].p1];
    if (a !== undefined && b !== undefined && a !== b) arrows.push({ player: "p1", lane: j, forward: b > a });
  }
  for (let i = 0; i < 2; i++) {
    const [a, b] = [cells[i][0].p2, cells[i][1].p2];
    if (a !== undefined && b !== undefined && a !== b) arrows.push({ player: "p2", lane: i, forward: b > a });
  }
  return arrows;
}
