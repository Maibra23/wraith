import type { ExportSections } from "@/types/export";
import { PDF_SETTINGS } from "./print-styles";
import { planPageSlices, quietRowTester } from "./page-breaks";
import { isSvgVizType, getSvgFromElement, getSvgDimensions, findChartSvgIndex } from "./svg-extractor";

export type PdfQualityPreset = "draft" | "standard" | "print" | "press";

export const PDF_QUALITY_PRESETS: Record<
  PdfQualityPreset,
  { dpi: number; jpegQuality: number; scale: number; pngCompression: boolean }
> = {
  draft: { dpi: 72, jpegQuality: 0.6, scale: 1, pngCompression: false },
  standard: { dpi: 150, jpegQuality: 0.75, scale: 2, pngCompression: false },
  print: { dpi: 300, jpegQuality: 0.85, scale: 3, pngCompression: true },
  press: { dpi: 300, jpegQuality: 0.92, scale: 4, pngCompression: true },
};

/** Yield to the main thread so UI (e.g. progress overlay) stays responsive. */
function yieldToMain(): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, 0));
}

/** Reusable canvas pool to avoid repeated allocations */
const canvasPool: HTMLCanvasElement[] = [];
const MAX_POOL_SIZE = 4;

function getPooledCanvas(): HTMLCanvasElement {
  return canvasPool.pop() || document.createElement("canvas");
}

function releaseCanvas(canvas: HTMLCanvasElement): void {
  // Clear the canvas before returning to pool
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
  }
  if (canvasPool.length < MAX_POOL_SIZE) {
    canvasPool.push(canvas);
  }
}

export interface GeneratePdfOptions {
  rootElement: HTMLElement;
  quality: PdfQualityPreset;
  sections: ExportSections;
  onProgress?: (step: string, percent: number) => void;
}

/**
 * Render SVG string to canvas at target scale for high-quality rasterization.
 * Uses canvas pooling for memory efficiency.
 */
async function renderSvgToCanvas(
  svgString: string,
  width: number,
  height: number,
  scale: number,
  backgroundColor = "#FFFFFF"
): Promise<HTMLCanvasElement> {
  return new Promise((resolve, reject) => {
    const canvas = getPooledCanvas();
    canvas.width = Math.ceil(width * scale);
    canvas.height = Math.ceil(height * scale);
    const ctx = canvas.getContext("2d", { alpha: false });
    if (!ctx) {
      reject(new Error("Could not get canvas context"));
      return;
    }

    // Fill background
    ctx.fillStyle = backgroundColor;
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    // Ensure SVG has explicit dimensions for rendering
    let processedSvg = svgString;
    if (!svgString.includes('width="') && !svgString.includes("width='")) {
      processedSvg = svgString.replace(
        "<svg",
        `<svg width="${width}" height="${height}"`
      );
    }

    const blob = new Blob([processedSvg], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const img = new Image();

    img.onload = () => {
      // Use high-quality image scaling
      ctx.imageSmoothingEnabled = true;
      ctx.imageSmoothingQuality = "high";
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);
      resolve(canvas);
    };

    img.onerror = () => {
      URL.revokeObjectURL(url);
      releaseCanvas(canvas);
      reject(new Error("Failed to load SVG as image"));
    };

    img.src = url;
  });
}

/**
 * Chart libraries size the boxes around a chart in on-screen pixels (Recharts sets the
 * width of its wrapper). The PDF is laid out narrower, so those boxes would push the chart
 * image past the page edge. Let them follow the container instead.
 */
function fitChartToContainer(svg: Element, container: HTMLElement): void {
  for (let el = svg.parentElement; el && el !== container; el = el.parentElement) {
    if (el.style.width.endsWith("px")) el.style.width = "100%";
    if (el.style.height.endsWith("px")) el.style.height = "auto";
  }
}

/**
 * Process visualization containers: extract SVGs and render to high-quality canvas.
 * Supports all SVG-based visualization types for optimal PDF quality.
 */
async function processVisualizationSvgs(
  rootElement: HTMLElement,
  scale: number,
  onProgress?: (current: number, total: number) => void
): Promise<Map<HTMLElement, HTMLCanvasElement>> {
  const vizContainers = rootElement.querySelectorAll("[data-export-viz]");
  const processedMap = new Map<HTMLElement, HTMLCanvasElement>();
  const svgContainers: HTMLElement[] = [];

  // First pass: identify all SVG-based visualizations
  for (const container of vizContainers) {
    if (!(container instanceof HTMLElement)) continue;
    const vizType = container.getAttribute("data-viz-type");
    if (vizType && isSvgVizType(vizType)) {
      svgContainers.push(container);
    }
  }

  // Second pass: process SVGs in parallel batches for efficiency
  const batchSize = 2;
  for (let i = 0; i < svgContainers.length; i += batchSize) {
    const batch = svgContainers.slice(i, i + batchSize);
    const promises = batch.map(async (container) => {
      const svgString = getSvgFromElement(container);
      if (!svgString) return null;

      try {
        // Try to get dimensions from SVG itself first
        const svgDims = getSvgDimensions(svgString);
        const rect = container.getBoundingClientRect();

        // Use SVG dimensions if available, otherwise fall back to bounding rect
        const width = svgDims?.width || Math.max(rect.width, 400);
        const height = svgDims?.height || Math.max(rect.height, 200);

        const canvas = await renderSvgToCanvas(svgString, width, height, scale);
        return { container, canvas };
      } catch {
        // Fallback to html2canvas for this container
        return null;
      }
    });

    const results = await Promise.all(promises);
    for (const result of results) {
      if (result) {
        processedMap.set(result.container, result.canvas);
      }
    }

    onProgress?.(Math.min(i + batchSize, svgContainers.length), svgContainers.length);
    await yieldToMain();
  }

  return processedMap;
}

/**
 * Generate a PDF from the print document root element.
 * Uses hybrid approach: SVG extraction for charts (rendered at high DPI),
 * html2canvas with JPEG compression for other content, multi-page A4 layout.
 *
 * Optimizations:
 * - Canvas pooling to reduce memory allocations
 * - Parallel SVG processing in batches
 * - Smart image format selection (PNG for charts, JPEG for content)
 * - Progressive page generation with memory cleanup
 */
export async function generatePdf(options: GeneratePdfOptions): Promise<Blob> {
  const { rootElement, quality, onProgress } = options;
  const preset = PDF_QUALITY_PRESETS[quality];
  const { contentWidth, contentHeight, margins } = PDF_SETTINGS;

  onProgress?.("Preparing document...", 5);
  await yieldToMain();

  const html2canvas = (await import("html2canvas-pro")).default;
  const { jsPDF } = await import("jspdf");
  await yieldToMain();

  onProgress?.("Extracting charts...", 10);

  // Process SVG visualizations for high-quality rendering
  const svgCanvasMap = await processVisualizationSvgs(
    rootElement,
    preset.scale,
    (current, total) => {
      const progress = 10 + (20 * current) / Math.max(total, 1);
      onProgress?.(`Processing chart ${current} of ${total}...`, progress);
    }
  );
  await yieldToMain();

  onProgress?.("Capturing content...", 30);

  // Build a map of container indices for matching in cloned DOM
  const containerIndices = new Map<HTMLElement, number>();
  const originalContainers = rootElement.querySelectorAll("[data-export-viz]");
  originalContainers.forEach((container, index) => {
    if (container instanceof HTMLElement) {
      containerIndices.set(container, index);
    }
  });

  // Capture the full document with html2canvas
  const canvas = await html2canvas(rootElement, {
    scale: preset.scale,
    useCORS: true,
    logging: false,
    backgroundColor: "#FFFFFF",
    windowWidth: 800,
    onclone: (clonedDoc, clonedElement) => {
      // Replace SVG containers with their high-res canvas versions in the clone
      const clonedVizContainers = clonedElement.querySelectorAll("[data-export-viz]");

      clonedVizContainers.forEach((clonedContainer, index) => {
        if (!(clonedContainer instanceof HTMLElement)) return;

        // Find matching original container by index
        const originalContainer = originalContainers[index];
        if (!(originalContainer instanceof HTMLElement)) return;

        const highResCanvas = svgCanvasMap.get(originalContainer);
        if (!highResCanvas) return;

        // Replace SVG with img from high-res canvas
        const svg = clonedContainer.querySelectorAll("svg")[findChartSvgIndex(originalContainer)];
        if (svg) {
          fitChartToContainer(svg, clonedContainer);
          const img = clonedDoc.createElement("img");
          // Use PNG for charts to preserve quality (no JPEG artifacts on lines/text)
          img.src = highResCanvas.toDataURL("image/png");
          img.style.width = "100%";
          img.style.height = "auto";
          svg.replaceWith(img);
        }
      });
    },
  });
  await yieldToMain();

  onProgress?.("Generating PDF...", 50);

  // Release SVG canvases back to pool
  for (const svgCanvas of svgCanvasMap.values()) {
    releaseCanvas(svgCanvas);
  }
  svgCanvasMap.clear();

  const pageHeightPx = Math.floor((contentHeight * canvas.width) / contentWidth);
  const captureCtx = canvas.getContext("2d");
  const slices = planPageSlices(
    canvas.height,
    pageHeightPx,
    captureCtx ? quietRowTester(captureCtx, canvas.width, canvas.height) : () => false
  );
  const pageCount = slices.length;

  const pdf = new jsPDF({
    orientation: PDF_SETTINGS.orientation,
    unit: PDF_SETTINGS.unit,
    format: PDF_SETTINGS.format,
    compress: true, // Enable PDF compression
  });

  pdf.setDocumentProperties({
    title: "Wraith Analysis Report",
    creator: "Wraith",
    subject: "Game Theory Analysis",
  });

  const jpegQuality = preset.jpegQuality;

  for (let page = 0; page < pageCount; page++) {
    if (page > 0) {
      pdf.addPage();
    }

    const { y: sourceY, height: sourceHeight } = slices[page];

    // Use pooled canvas for page slicing
    const pageCanvas = getPooledCanvas();
    pageCanvas.width = canvas.width;
    pageCanvas.height = Math.ceil(sourceHeight);
    const ctx = pageCanvas.getContext("2d", { alpha: false });

    if (ctx) {
      ctx.fillStyle = "#FFFFFF";
      ctx.fillRect(0, 0, pageCanvas.width, pageCanvas.height);
      ctx.drawImage(
        canvas,
        0,
        sourceY,
        canvas.width,
        sourceHeight,
        0,
        0,
        canvas.width,
        sourceHeight
      );

      // Use JPEG for page content (good compression, acceptable quality)
      const pageImgData = pageCanvas.toDataURL("image/jpeg", jpegQuality);
      const sliceHeightMm = (sourceHeight * contentWidth) / canvas.width;

      pdf.addImage(
        pageImgData,
        "JPEG",
        margins.left,
        margins.top,
        contentWidth,
        sliceHeightMm,
        undefined, // alias
        "FAST" // compression mode
      );

      // Release canvas back to pool
      releaseCanvas(pageCanvas);
    }

    onProgress?.(
      `Creating page ${page + 1} of ${pageCount}...`,
      50 + (45 * (page + 1)) / pageCount
    );
    await yieldToMain();
  }

  onProgress?.("Optimizing file size...", 98);

  const blob = pdf.output("blob");
  onProgress?.("Complete!", 100);
  return blob;
}

/**
 * Payload for PDF assembly in a Web Worker (avoids blocking main thread during jsPDF work).
 * Main thread captures to canvas and converts to blob; worker assembles pages and returns blob.
 */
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

/**
 * Run the DOM-dependent capture (SVG extraction + html2canvas) and return a payload
 * that can be sent to a Web Worker for PDF assembly. Caller is responsible for
 * converting the canvas to a blob and passing it to the worker.
 */
export async function captureToPdfPayload(options: GeneratePdfOptions): Promise<{
  canvas: HTMLCanvasElement;
  payload: Omit<PdfWorkerPayload, "blob">;
}> {
  const { rootElement, quality, onProgress } = options;
  const preset = PDF_QUALITY_PRESETS[quality];
  const { contentWidth, contentHeight, margins } = PDF_SETTINGS;

  onProgress?.("Preparing document...", 5);
  await yieldToMain();

  const html2canvas = (await import("html2canvas-pro")).default;
  await yieldToMain();

  onProgress?.("Extracting charts...", 10);

  const svgCanvasMap = await processVisualizationSvgs(
    rootElement,
    preset.scale,
    (current, total) => {
      const progress = 10 + (20 * current) / Math.max(total, 1);
      onProgress?.(`Processing chart ${current} of ${total}...`, progress);
    }
  );
  await yieldToMain();

  onProgress?.("Capturing content...", 30);

  const containerIndices = new Map<HTMLElement, number>();
  const originalContainers = rootElement.querySelectorAll("[data-export-viz]");
  originalContainers.forEach((container, index) => {
    if (container instanceof HTMLElement) {
      containerIndices.set(container, index);
    }
  });

  const canvas = await html2canvas(rootElement, {
    scale: preset.scale,
    useCORS: true,
    logging: false,
    backgroundColor: "#FFFFFF",
    windowWidth: 800,
    onclone: (clonedDoc, clonedElement) => {
      const clonedVizContainers = clonedElement.querySelectorAll("[data-export-viz]");
      clonedVizContainers.forEach((clonedContainer, index) => {
        if (!(clonedContainer instanceof HTMLElement)) return;
        const originalContainer = originalContainers[index];
        if (!(originalContainer instanceof HTMLElement)) return;
        const highResCanvas = svgCanvasMap.get(originalContainer);
        if (!highResCanvas) return;
        const svg = clonedContainer.querySelectorAll("svg")[findChartSvgIndex(originalContainer)];
        if (svg) {
          fitChartToContainer(svg, clonedContainer);
          const img = clonedDoc.createElement("img");
          img.src = highResCanvas.toDataURL("image/png");
          img.style.width = "100%";
          img.style.height = "auto";
          svg.replaceWith(img);
        }
      });
    },
  });
  await yieldToMain();

  for (const c of svgCanvasMap.values()) {
    releaseCanvas(c);
  }
  svgCanvasMap.clear();

  const payload: Omit<PdfWorkerPayload, "blob"> = {
    width: canvas.width,
    height: canvas.height,
    contentWidthMm: contentWidth,
    contentHeightMm: contentHeight,
    marginsLeft: margins.left,
    marginsTop: margins.top,
    jpegQuality: preset.jpegQuality,
  };

  return { canvas, payload };
}
