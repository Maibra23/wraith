import { readFileSync } from "fs";
import { join } from "path";

const css = readFileSync(join(__dirname, "../../app/globals.css"), "utf8");
const [screenCss, printCss] = css.split("@media print");

type Rgb = [number, number, number];

function token(source: string, name: string): Rgb {
  const line = source.split("\n").find((l) => l.trim().startsWith(`--c-${name}:`));
  if (!line) throw new Error(`--c-${name} is missing`);
  const [r, g, b] = line.split(":")[1].split(";")[0].trim().split(" ").map(Number);
  return [r, g, b];
}

function luminance(rgb: Rgb): number {
  const [r, g, b] = rgb.map((v) => {
    const s = v / 255;
    return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: Rgb, b: Rgb): number {
  const [low, high] = [luminance(a), luminance(b)].sort((x, y) => x - y);
  return (high + 0.05) / (low + 0.05);
}

const TEXT = ["foreground", "muted", "primary", "player-a", "player-b", "success", "warning", "danger"];
const SERIES = ["series-3", "series-4", "series-5", "series-6", "series-7"];

describe.each([
  ["screen", screenCss],
  ["print", printCss],
])("%s colours", (_name, source) => {
  it.each([...TEXT, ...SERIES])("%s is readable on every surface", (name) => {
    for (const surface of ["background", "card", "elevated"]) {
      expect(contrast(token(source, name), token(source, surface))).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("has readable text on buttons", () => {
    for (const fill of ["primary", "primary-hover", "danger"]) {
      expect(contrast(token(source, "on-primary"), token(source, fill))).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("shows field borders at 3:1", () => {
    expect(contrast(token(source, "line-strong"), token(source, "background"))).toBeGreaterThanOrEqual(3);
  });
});

it("keeps the main colours of the design", () => {
  expect(token(screenCss, "background")).toEqual([0x0f, 0x12, 0x18]);
  expect(token(screenCss, "card")).toEqual([0x1e, 0x23, 0x30]);
  expect(token(screenCss, "player-a")).toEqual([0xe3, 0xa6, 0x3f]);
  expect(token(screenCss, "player-b")).toEqual([0x5b, 0xbb, 0xd0]);
});
