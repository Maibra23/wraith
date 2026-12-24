/**
 * Print-optimized constants for PDF export.
 * Light color palette, typography, and A4 layout dimensions.
 */

export const PRINT_COLORS = {
  background: "#FFFFFF",
  text: {
    primary: "#1a1a1a",
    secondary: "#4a4a4a",
    muted: "#6b7280",
  },
  accent: {
    primary: "#2563eb",
    success: "#059669",
    warning: "#d97706",
  },
  border: "#e5e7eb",
} as const;

/** Chart series in the PDF, in player order. */
export const PRINT_SERIES = ["#3b82f6", "#22c55e", "#f59e0b", "#ef4444", "#a855f7", "#ec4899", "#06b6d4"] as const;

export const PDF_SETTINGS = {
  format: "a4" as const,
  orientation: "portrait" as const,
  unit: "mm" as const,
  margins: { top: 20, bottom: 20, left: 15, right: 15 },
  contentWidth: 180, // 210 - 15 - 15
  contentHeight: 257, // 297 - 20 - 20
} as const;

/** Font sizes in pt for print typography */
export const PRINT_TYPOGRAPHY = {
  titleSize: 14,
  sectionTitleSize: 10,
  bodySize: 10,
  smallSize: 9,
} as const;

/** Spacing in mm for A4 layout */
export const PRINT_SPACING = {
  sectionGap: 6,
  blockGap: 4,
  padding: 6,
} as const;
