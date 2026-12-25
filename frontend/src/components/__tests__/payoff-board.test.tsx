import { render, screen, within } from "@testing-library/react";
import { PayoffBoard } from "../visualization/payoff-board";

const dilemma = {
  rows: ["Help", "Skip"],
  cols: ["Help", "Skip"],
  cells: [
    [{ p1: 7, p2: 7 }, { p1: 0, p2: 10 }],
    [{ p1: 10, p2: 0 }, { p1: 4, p2: 4 }],
  ],
  player1Label: "You",
  player2Label: "Sam",
};

describe("PayoffBoard", () => {
  it("is a table with named rows and columns", () => {
    render(<PayoffBoard {...dilemma} marks={[{ row: 1, col: 1, label: "Equilibrium" }]} />);
    expect(screen.getByRole("columnheader", { name: "Sam: Skip" })).toBeInTheDocument();
    const row = screen.getByRole("rowheader", { name: "You: Skip" }).closest("tr") as HTMLElement;
    expect(within(row).getByText("Equilibrium")).toBeInTheDocument();
  });

  it("draws four arrows for a 2x2 game and none for a 3x2 game", () => {
    const { rerender } = render(<PayoffBoard {...dilemma} />);
    expect(screen.getAllByTestId("move-arrow")).toHaveLength(4);
    rerender(<PayoffBoard {...dilemma} rows={["A", "B", "C"]} cells={[...dilemma.cells, [{ p1: 1, p2: 1 }, { p1: 2, p2: 2 }]]} />);
    expect(screen.queryAllByTestId("move-arrow")).toHaveLength(0);
  });

  it("shows every mark, says what other players are held at, and survives missing payoffs", () => {
    render(
      <PayoffBoard
        {...dilemma}
        cells={[[{ p1: 7 }, {}], [{}, {}]]}
        marks={[{ row: 0, col: 0, label: "Sustained by repetition" }, { row: 1, col: 1, label: "One-round equilibrium" }]}
        extraPlayers={[{ id: "p3", name: "Kim", fixed_action: "Wait" }]}
      />,
    );
    expect(screen.getByText("Sustained by repetition")).toBeInTheDocument();
    expect(screen.getByText("One-round equilibrium")).toBeInTheDocument();
    expect(screen.getByText(/Kim at Wait/)).toBeInTheDocument();
  });
});
