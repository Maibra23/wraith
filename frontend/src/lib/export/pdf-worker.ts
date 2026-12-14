/**
 * Web Worker: assembles PDF from a full-document image blob.
 * Receives blob + dimensions from main thread (after capture), builds multi-page PDF with jsPDF, posts blob back.
 * Keeps main thread responsive during PDF assembly and compression.
 */

import { jsPDF } from "jspdf";
import { planPageSlices, quietRowTester } from "./page-breaks";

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
    const pageHeightPx = Math.floor((contentHeightMm * width) / contentWidthMm);

    // Pixel reads for the page-break search, one band of the image at a time
    const band = new OffscreenCanvas(width, 1);
    const bandCtx = band.getContext("2d", { willReadFrequently: true });
    if (!bandCtx) {
      throw new Error("OffscreenCanvas 2d context failed");
    }
    const bandSource = {
      getImageData: (sx: number, sy: number, sw: number, sh: number) => {
        band.height = sh; // resizing also clears it
        bandCtx.drawImage(bitmap, sx, sy, sw, sh, 0, 0, sw, sh);
        return bandCtx.getImageData(0, 0, sw, sh);
      },
    };
    const slices = planPageSlices(height, pageHeightPx, quietRowTester(bandSource, width, height));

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

    for (let page = 0; page < slices.length; page++) {
      if (page > 0) {
        pdf.addPage();
      }

      const { y: sourceY, height: sourceHeight } = slices[page];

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
      // OffscreenCanvas has no toDataURL; convertToBlob is its JPEG encoder
      const pageJpeg = await offscreen.convertToBlob({ type: "image/jpeg", quality: jpegQuality });
      const pageBytes = new Uint8Array(await pageJpeg.arrayBuffer());

      pdf.addImage(
        pageBytes,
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
