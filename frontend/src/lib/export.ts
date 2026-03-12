import type { AnalysisResult } from "@/types/analysis";
import type { ExportSections } from "@/types/export";
import { normalizeDisplayText } from "@/lib/normalize-display-text";
import type { PdfQualityPreset } from "@/lib/export/pdf-generator";

export type { PdfQualityPreset } from "@/lib/export/pdf-generator";

export interface PdfExportOptions {
  sections: ExportSections;
  quality?: PdfQualityPreset;
  onProgress?: (step: string, percent: number) => void;
}

/** Normalize text fields in a copy of the result for export. */
function normalizedResultForExport(result: AnalysisResult): AnalysisResult {
  const n = (s: string | undefined): string => (s ? normalizeDisplayText(s) : s ?? "");
  return {
    ...result,
    classification: {
      ...result.classification,
      reasoning: n(result.classification.reasoning),
    },
    solution: {
      ...result.solution,
      recommended_strategy: n(result.solution.recommended_strategy),
      expected_outcome: n(result.solution.expected_outcome),
    },
    explanation: {
      summary: n(result.explanation.summary),
      action: n(result.explanation.action),
      opponent_perspective: n(result.explanation.opponent_perspective),
      outcome: n(result.explanation.outcome),
      insights: n(result.explanation.insights),
      caveats: n(result.explanation.caveats),
      assumptions: (result.explanation.assumptions ?? []).map((a) => n(a) ?? a),
    },
  };
}

/**
 * Export analysis as JSON and trigger download. Text is normalized (no em/en dashes or extra symbols).
 */
export function exportToJSON(result: AnalysisResult): void {
  const payload = normalizedResultForExport(result);
  const blob = new Blob([JSON.stringify(payload, null, 2)], {
    type: "application/json",
  });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `wraith-analysis-${result.analysis_id}.json`;
  a.click();
  URL.revokeObjectURL(url);
}

/**
 * PDF export is in @/lib/export-pdf (lazy-loaded to reduce dev memory).
 * Use: const { exportToPDFViaWorker } = await import("@/lib/export-pdf");
 */
