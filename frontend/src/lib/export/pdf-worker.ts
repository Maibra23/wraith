/**
 * Web Worker: assembles PDF from a full-document image blob.
 * Receives blob + dimensions from main thread (after capture), builds multi-page PDF with jsPDF, posts blob back.
 * Keeps main thread responsive during PDF assembly and compression.
 */

import { jsPDF } from "jspdf";

export interface PdfWorkerPayload {
  blob: Blob;
  width: number;
  height: number;
  contentWidthMm: number;
  contentHeightMm: number;
  marginsLeft: number;
  marginsTop: number;
  jpegQuality: number;
}

self.onmessage = async (e: MessageEvent<PdfWorkerPayload>) => {
  const {
    blob,
    width,
    height,
    contentWidthMm,
    contentHeightMm,
    marginsLeft,
    marginsTop,
    jpegQuality,
  } = e.data;

  try {
    const bitmap = await createImageBitmap(blob);
    const imgHeightMm = (height * contentWidthMm) / width;
    const pageCount = Math.ceil(imgHeightMm / contentHeightMm);

    const pdf = new jsPDF({
      orientation: "portrait",
      unit: "mm",
      format: "a4",
      compress: true,
    });
    pdf.setDocumentProperties({
      title: "Wraith Analysis Report",
      creator: "Wraith",
      subject: "Game Theory Analysis",
    });

    for (let page = 0; page < pageCount; page++) {
      if (page > 0) {
        pdf.addPage();
      }

      const sourceY = page * (height / pageCount);
      const sourceHeight = height / pageCount;

      const offscreen = new OffscreenCanvas(width, Math.ceil(sourceHeight));
      const ctx = offscreen.getContext("2d", { alpha: false });
      if (!ctx) {
        throw new Error("OffscreenCanvas 2d context failed");
      }
      ctx.fillStyle = "#FFFFFF";
      ctx.fillRect(0, 0, offscreen.width, offscreen.height);
      ctx.drawImage(
        bitmap,
        0,
        sourceY,
        width,
        sourceHeight,
        0,
        0,
        width,
        sourceHeight
      );

      const sliceHeightMm = (sourceHeight * contentWidthMm) / width;
      const pageDataUrl = (offscreen as unknown as HTMLCanvasElement).toDataURL(
        "image/jpeg",
        jpegQuality
      );

      pdf.addImage(
        pageDataUrl,
        "JPEG",
        marginsLeft,
        marginsTop,
        contentWidthMm,
        sliceHeightMm,
        undefined,
        "FAST"
      );
    }

    bitmap.close();
    const outBlob = pdf.output("blob");
    self.postMessage({ success: true, blob: outBlob });
  } catch (err) {
    self.postMessage({
      success: false,
      error: err instanceof Error ? err.message : String(err),
    });
  }
};
