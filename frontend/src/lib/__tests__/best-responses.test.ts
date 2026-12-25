import { bestResponses, moveArrows } from "../best-responses";

const prisoners = [
  [{ p1: 7, p2: 7 }, { p1: 0, p2: 10 }],
  [{ p1: 10, p2: 0 }, { p1: 4, p2: 4 }],
];
const pennies = [
  [{ p1: 1, p2: -1 }, { p1: -1, p2: 1 }],
  [{ p1: -1, p2: 1 }, { p1: 1, p2: -1 }],
];

describe("bestResponses", () => {
  it("finds the one cell where both play a best response in a prisoner's dilemma", () => {
    const { p1, p2 } = bestResponses(prisoners);
    expect(p1).toEqual([[false, false], [true, true]]);
    expect(p2).toEqual([[false, true], [false, true]]);
  });

  it("has no such cell in matching pennies", () => {
    const { p1, p2 } = bestResponses(pennies);
    expect(p1.flat().some((v, i) => v && p2.flat()[i])).toBe(false);
  });

  it("marks every tied cell and skips a line with a missing payoff", () => {
    expect(bestResponses([[{ p1: 5, p2: 1 }], [{ p1: 5, p2: 2 }]]).p1).toEqual([[true], [true]]);
    expect(bestResponses([[{ p1: 5 }], [{}]]).p1).toEqual([[false], [false]]);
  });
});

describe("moveArrows", () => {
  it("points every arrow to the dominant move", () => {
    expect(moveArrows(prisoners)).toHaveLength(4);
    expect(moveArrows(prisoners).every((a) => a.forward)).toBe(true);
  });

  it("draws nothing for ties or for tables larger than 2x2", () => {
    expect(moveArrows([[{ p1: 1, p2: 1 }, { p1: 1, p2: 1 }], [{ p1: 1, p2: 1 }, { p1: 1, p2: 1 }]])).toEqual([]);
    expect(moveArrows([...prisoners, [{ p1: 1, p2: 1 }, { p1: 1, p2: 1 }]])).toEqual([]);
  });
});
