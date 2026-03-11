/**
 * PDF export (lazy-loaded). Import this module only when the user triggers PDF export
 * so that pdf-generator and html2canvas/jsPDF are not loaded on initial export page visit.
 */
import type { AnalysisResult } from "@/types/analysis";
import type { ExportSections } from "@/types/export";
import type { PdfQualityPreset } from "@/lib/export/pdf-generator";
import { generatePdf, captureToPdfPayload } from "@/lib/export/pdf-generator";

export type { PdfQualityPreset };

export interface PdfExportOptions {
  sections: ExportSections;
  quality?: PdfQualityPreset;
  onProgress?: (step: string, percent: number) => void;
}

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
