import { PRINT_COLORS, PRINT_SERIES } from "@/lib/export/print-styles";

const token = (name: string) => `rgb(var(--c-${name}))`;

/** Chart colours on screen, read from globals.css. */
export const SCREEN_CHART = {
  background: token("background"),
  card: token("card"),
  elevated: token("elevated"),
  text: token("foreground"),
  muted: token("muted"),
  line: token("line"),
  axis: token("line-strong"),
  onFill: token("on-primary"),
  playerA: token("player-a"),
  playerB: token("player-b"),
  success: token("success"),
  warning: token("warning"),
  danger: token("danger"),
} as const;

const SCREEN_SERIES = [
  token("player-a"),
  token("player-b"),
  token("series-3"),
  token("series-4"),
  token("series-5"),
  token("series-6"),
  token("series-7"),
];

/** One colour per player or series. The PDF keeps its own palette. */
export function seriesColors(printMode?: boolean): readonly string[] {
  return printMode ? PRINT_SERIES : SCREEN_SERIES;
}

/** Grid, axis and tooltip colours of the Recharts charts. */
export function chartTheme(printMode?: boolean) {
  return printMode
    ? {
        grid: PRINT_COLORS.border,
        axis: PRINT_COLORS.border,
        tick: PRINT_COLORS.text.primary,
        tooltipBg: PRINT_COLORS.background,
        tooltipBorder: PRINT_COLORS.border,
        tooltipLabel: PRINT_COLORS.text.primary,
        tooltipItem: PRINT_COLORS.text.secondary,
      }
    : {
        grid: SCREEN_CHART.line,
        axis: SCREEN_CHART.axis,
        tick: SCREEN_CHART.muted,
        tooltipBg: SCREEN_CHART.elevated,
        tooltipBorder: SCREEN_CHART.axis,
        tooltipLabel: SCREEN_CHART.text,
        tooltipItem: SCREEN_CHART.text,
      };
}
