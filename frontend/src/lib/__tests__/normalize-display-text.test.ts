import { normalizeDisplayText } from "@/lib/normalize-display-text";

describe("normalizeDisplayText", () => {
  it("turns a dash pause into a comma after the word", () => {
    expect(normalizeDisplayText("help each other — without knowing")).toBe("help each other, without knowing");
    expect(normalizeDisplayText("safe—but costly")).toBe("safe, but costly");
    expect(normalizeDisplayText("a - b")).toBe("a, b");
  });

  it("keeps number ranges and hyphenated words", () => {
    expect(normalizeDisplayText("rate it 3–5 out of 10")).toBe("rate it 3-5 out of 10");
    expect(normalizeDisplayText("a well-known result")).toBe("a well-known result");
  });

  it("does not leave a comma before other punctuation", () => {
    expect(normalizeDisplayText("they both lose —.")).toBe("they both lose.");
  });

  it("turns a leading dash into a bullet", () => {
    expect(normalizeDisplayText("— first point")).toBe("* first point");
    expect(normalizeDisplayText("- second point")).toBe("* second point");
  });

  it("keeps a greater-than sign and removes a quote marker", () => {
    expect(normalizeDisplayText("T > R and S > P")).toBe("T > R and S > P");
    expect(normalizeDisplayText("> In short, go")).toBe("In short, go");
  });

  it("handles empty input", () => {
    expect(normalizeDisplayText(null)).toBe("");
    expect(normalizeDisplayText(undefined)).toBe("");
  });
});
