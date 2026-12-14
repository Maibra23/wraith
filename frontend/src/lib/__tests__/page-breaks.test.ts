import { planPageSlices } from "@/lib/export/page-breaks";

describe("planPageSlices", () => {
  it("cuts at the lowest quiet row in the last quarter of a page", () => {
    // Text everywhere except rows 90 and 180
    const quiet = (y: number) => y === 90 || y === 180;
    expect(planPageSlices(250, 100, quiet)).toEqual([
      { y: 0, height: 90 },
      { y: 90, height: 90 },
      { y: 180, height: 70 },
    ]);
  });

  it("cuts at full height when the last quarter has no quiet row", () => {
    const quiet = (y: number) => y === 50; // too high up the page to use
    expect(planPageSlices(250, 100, quiet)).toEqual([
      { y: 0, height: 100 },
      { y: 100, height: 100 },
      { y: 200, height: 50 },
    ]);
  });

  it("keeps a short document on one page", () => {
    expect(planPageSlices(60, 100, () => true)).toEqual([{ y: 0, height: 60 }]);
  });
});
