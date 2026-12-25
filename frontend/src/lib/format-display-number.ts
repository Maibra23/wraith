/**
 * Format numbers for user display.
 *
 * - Small/medium values (|v| < 100,000): one decimal place (e.g. "3.0", "-42.5")
 * - Large values: compact notation with suffix (e.g. "3B", "2.5M", "150K")
 * - Very small decimals: up to 4 significant figures (e.g. "0.0001")
 * - Zero: "0"
 */

const SUFFIXES: [number, string][] = [
  [1e12, "T"],
  [1e9, "B"],
  [1e6, "M"],
  [1e3, "K"],
];

export function formatDisplayNumber(value: number): string {
  if (value === 0) return "0";

  const abs = Math.abs(value);

  // Very small values — show enough decimal places to be meaningful
  if (abs > 0 && abs < 0.01) {
    return value.toPrecision(3);
  }

  // Large values — use compact suffixes
  if (abs >= 100_000) {
    for (const [threshold, suffix] of SUFFIXES) {
      if (abs >= threshold) {
        const scaled = value / threshold;
        // If it's a clean integer after scaling, skip the decimal
        if (Number.isInteger(scaled) || Math.abs(scaled - Math.round(scaled)) < 0.05) {
          return `${Math.round(scaled)}${suffix}`;
        }
        return `${scaled.toFixed(1)}${suffix}`;
      }
    }
  }

  // Standard range — one decimal place, but drop trailing .0 for integers (14.999999999999998 is 15)
  if (Math.abs(value - Math.round(value)) < 1e-9) {
    return Math.round(value).toString();
  }
  return value.toFixed(1);
}

/** Value in 0–1 range; returns e.g. "85.0%". */
export function formatDisplayPercent(value: number): string {
  return (value * 100).toFixed(1) + "%";
}

/** Value already in 0–100 range (e.g. from backend); returns e.g. "40.7%". */
export function formatDisplayPercentFrom100(value: number): string {
  return Number(value).toFixed(1) + "%";
}
