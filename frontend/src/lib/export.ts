import type { AnalysisResult } from "@/types/analysis";
import type { ExportSections } from "@/types/export";
import { normalizeDisplayText } from "@/lib/normalize-display-text";
import type { PdfQualityPreset } from "@/lib/export/pdf-generator";
import { generatePdf, captureToPdfPayload } from "@/lib/export/pdf-generator";

export type { PdfQualityPreset } from "@/lib/export/pdf-generator";

export interface PdfExportOptions {
  sections: ExportSections;
  quality?: PdfQualityPreset;
  onProgress?: (step: string, percent: number) => void;
}

/**
 * Copy text to clipboard. Returns true on success.
 */
export async function copyToClipboard(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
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
 * Build markdown representation of the analysis. Uses normalized text (no em/en dashes or extra symbols).
 */
function buildMarkdown(result: AnalysisResult): string {
  const { classification, solution, explanation, metadata } = result;
  const n = (s: string | undefined) => (s ? normalizeDisplayText(s) : "");
  const lines: string[] = [
    "# Wraith Analysis",
    "",
    "## Classification",
    `* **Game type:** ${classification.primary_classification}`,
    `* **Confidence:** ${Math.round(classification.confidence * 100)}%`,
    classification.reasoning ? `* **Reasoning:** ${n(classification.reasoning)}` : "",
    "",
    "## Recommendation",
    n(solution.recommended_strategy),
    "",
    "### Expected outcome",
    n(solution.expected_outcome),
    "",
    "## Explanation",
    "",
  ];
  const sections: [string, string][] = [
    ["Situation Summary", explanation.summary],
    ["Recommended Action", explanation.action],
    ["Opponent's Perspective", explanation.opponent_perspective],
    ["Expected Outcome", explanation.outcome],
    ["Key Insights", explanation.insights],
    ["Important Caveats", explanation.caveats],
  ];
  for (const [title, content] of sections) {
    if (content) {
      lines.push(`### ${title}`, "", n(content), "");
    }
  }
  if (explanation.assumptions?.length) {
    lines.push("### Assumptions", "");
    explanation.assumptions.forEach((a) => lines.push(`* ${n(a)}`));
    lines.push("");
  }
  lines.push(
    "## Metadata",
    `* Processing time: ${metadata.processing_time_ms} ms`,
    `* Verification passed: ${metadata.verification_passed}`,
    ""
  );
  return lines.join("\n");
}

/**
 * Export analysis as Markdown and trigger download.
 */
export function exportToMarkdown(result: AnalysisResult): void {
  const md = buildMarkdown(result);
  const blob = new Blob([md], { type: "text/markdown" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `wraith-analysis-${result.analysis_id}.md`;
  a.click();
  URL.revokeObjectURL(url);
}

/**
 * Export analysis as PDF using the print document element.
 * Uses quality presets (draft/standard/print/press), JPEG compression, and multi-page A4 output.
 */
export async function exportToPDF(
  result: AnalysisResult,
  printDocumentElement: HTMLElement | null,
  options: PdfExportOptions
): Promise<void> {
  if (!printDocumentElement) {
    throw new Error("No element to capture");
  }

  const { sections, quality = "standard", onProgress } = options;

  const blob = await generatePdf({
    rootElement: printDocumentElement,
    quality,
    sections,
    onProgress,
  });

  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `wraith-analysis-${result.analysis_id}.pdf`;
  a.click();
  URL.revokeObjectURL(url);
}

/**
 * Export PDF using a Web Worker for assembly so the main thread stays responsive.
 * Capture (DOM) runs on main thread with progress; jsPDF assembly runs in the worker.
 * Falls back to exportToPDF if Worker or OffscreenCanvas is not supported.
 */
export async function exportToPDFViaWorker(
  result: AnalysisResult,
  printDocumentElement: HTMLElement | null,
  options: PdfExportOptions
): Promise<void> {
  if (!printDocumentElement) {
    throw new Error("No element to capture");
  }

  const { sections, quality = "standard", onProgress } = options;

  onProgress?.("Starting...", 0);
  const { canvas, payload } = await captureToPdfPayload({
    rootElement: printDocumentElement,
    quality,
    sections,
    onProgress,
  });

  onProgress?.("Assembling PDF...", 85);

  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (blob) => {
        if (!blob) {
          reject(new Error("Failed to encode document image"));
          return;
        }
        if (typeof Worker === "undefined") {
          exportToPDF(result, printDocumentElement, options).then(resolve).catch(reject);
          return;
        }
        try {
          const workerUrl = new URL("./export/pdf-worker.ts", import.meta.url);
          const worker = new Worker(workerUrl, { type: "module" });
          worker.postMessage({
            ...payload,
            blob,
          } as import("@/lib/export/pdf-worker").PdfWorkerPayload);
          worker.onmessage = (e: MessageEvent<{ success: boolean; blob?: Blob; error?: string }>) => {
            worker.terminate();
            if (e.data.success && e.data.blob) {
              const url = URL.createObjectURL(e.data.blob);
              const a = document.createElement("a");
              a.href = url;
              a.download = `wraith-analysis-${result.analysis_id}.pdf`;
              a.click();
              URL.revokeObjectURL(url);
              resolve();
            } else {
              reject(new Error(e.data.error ?? "PDF assembly failed"));
            }
          };
          worker.onerror = () => {
            worker.terminate();
            exportToPDF(result, printDocumentElement, options).then(resolve).catch(reject);
          };
        } catch {
          exportToPDF(result, printDocumentElement, options).then(resolve).catch(reject);
        }
      },
      "image/jpeg",
      payload.jpegQuality
    );
  });
}
