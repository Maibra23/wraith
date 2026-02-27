---
name: Export Page Professional Redesign
overview: Redesign the export page with a professional financial-reporting layout and a WYSIWYG PDF preview, and upgrade the export pipeline so the PDF (and other formats) include all results-page content with institutional-quality graphics (SVG preferred, 300 DPI PNG fallback), Arial/Helvetica typography, and sharp rendering without anti-aliasing blur.
todos: []
isProject: false
---

# Export Page and Export Pipeline – Professional Redesign

## Current state (findings)

- **Export page** ([frontend/src/components/export/export-page-content.tsx](frontend/src/components/export/export-page-content.tsx)): Two-column layout (preview left, export options right). Preview is text-only via [PdfPreview](frontend/src/components/export/pdf-preview.tsx) (classification, recommendation, explanation) and does **not** include any visualizations, recommendation card layout, or game-type badge.
- **PDF generation** ([frontend/src/lib/export.ts](frontend/src/lib/export.ts)): Uses `html2canvas` (scale 2) on the preview div, then `jsPDF` adds a single PNG. The PDF is a low-resolution screenshot of the text-only preview; no charts, no vector, no multi-page.
- **Results page** ([frontend/src/components/results/results-page-content.tsx](frontend/src/components/results/results-page-content.tsx)): Contains RecommendationCard, GameTypeBadge, VisualizationTabs (matrix, bar, game_tree, pareto_frontier, timeline, strategy_simplex, shapley_breakdown, bid_strategy), ExplanationPanel, AssumptionSliders. None of this is currently in the export.
- **Charts**: Recharts (Bar, Pareto, Timeline, BidStrategy, etc.) and GameTree render **SVG**. PayoffMatrix is HTML/CSS. Backend has no export/PDF routes; export is client-only.

---

## 1. Page redesign (export page UI)

**Goal:** Clean, professional layout aligned with the recommendation/results tab style; clear description of what the PDF contains; preview that matches the final exported document.

**Changes:**

- **Layout and typography**
  - Use the same layout pattern as results: [Container](frontend/src/components/layout/container.tsx) with `max-w-6xl` / LAYOUT maxWidth, consistent spacing and section hierarchy (match recommendation tab style per your rules).
  - Add a short “What’s in this export” section: bullet list describing that the PDF includes classification, recommendation, all visualizations, explanation, and metadata (no interactive sliders; current parameter values can be listed as text).
  - Use professional typography: restrict export preview and export-specific components to **Arial, Helvetica, sans-serif** (web-safe); apply in the preview wrapper and in any PDF/export markup so the preview matches the document.
- **Preview = final output (WYSIWYG)**
  - Replace the current `PdfPreview` (text-only box) with a new **Export Document Preview** component that renders the **exact** content that will appear in the PDF, in order:
    1. Title and metadata line (e.g. “Wraith Analysis Report”, analysis ID, date).
    2. Classification (game type, confidence, reasoning) – styled like results but export-friendly fonts.
    3. Recommendation section: same content as RecommendationCard (strategy, outcome, verification, confidence) in a print-style card layout (no interactive tooltips in preview; optional static “confidence band” text).
    4. **All visualizations** from the results page, in the same order as VisualizationTabs, with **all tabs expanded** (primary + secondary + advanced) so every chart that appears on results is visible in the preview and in the PDF. Use the same viz components (or export-specific variants, see below) so layout and content match.
    5. Explanation section: summary, action, opponent perspective, outcome, insights, caveats, assumptions (same structure as ExplanationPanel).
    6. Optional: short “Parameters” section listing current interactive parameter values (read-only), then footer (verification status, processing time).
  - Ensure the preview container has a defined width (e.g. A4 aspect or max width) and consistent padding so that scrolling the preview reflects how the PDF will flow (multi-page in implementation phase).
- **Export options panel**
  - Keep ExportCard grid (PDF, JSON, Markdown, Share). Optionally add a one-line note under PDF: “Includes all charts and tables from the results page.”
  - Ensure the PDF download button triggers the new export pipeline (see below), which uses the same content as the preview.

**Files to touch:**

- [frontend/src/components/export/export-page-content.tsx](frontend/src/components/export/export-page-content.tsx): New layout; “What’s in this export” copy; swap in the new Export Document Preview; wire PDF download to new pipeline.
- New component: `frontend/src/components/export/export-document-preview.tsx` (or similar): Renders the full export document (sections 1–6 above) with Arial/Helvetica and export-safe styles; used both for on-screen preview and as the source for PDF generation.
- [frontend/src/components/export/pdf-preview.tsx](frontend/src/components/export/pdf-preview.tsx): Either deprecated and replaced by the new preview, or reduced to a small “legacy” snippet; recommend replacing with the new component so one source of truth drives preview and PDF.

---

## 2. PDF content requirements (no omissions)

The exported PDF must include **at least**:

- Classification (game type, confidence %, reasoning).
- Recommendation (recommended strategy, expected outcome, verification status, confidence).
- **All visualizations** shown on the results page:
  - Payoff matrix (if present).
  - Bar (payoff) chart(s).
  - Game tree (if present).
  - Pareto frontier (if present).
  - Timeline (if present).
  - Strategy simplex (if present).
  - Shapley breakdown (if present).
  - Bid strategy chart (if present).
- Explanation (summary, action, opponent perspective, outcome, insights, caveats, assumptions).
- Metadata (verification passed, processing time, optional model/ID).

Implementation approach: the **same** Export Document Preview component that renders on the export page will be used as the DOM source for PDF generation (or the same data + template on the server if a backend path is added). So “what you see in the preview” = “what is in the PDF.” No separate logic that might omit a section.

---

## 3. Graphics and visualization standards

**Target:** Institutional quality – vector (SVG) first; where not feasible, high-resolution PNG (300 DPI, lossless).

**Strategy:**

- **Recharts (bar, Pareto, timeline, bid strategy, etc.):** Recharts renders SVG inside the chart container. Extract the SVG element from the DOM (e.g. from ResponsiveContainer’s wrapper), serialize to string, and embed in the PDF (e.g. via jsPDF + svg2pdf.js, or by drawing SVG to a canvas at high DPI and adding as PNG only if SVG embedding is not possible).
- **Game tree** ([frontend/src/components/visualization/game-tree.tsx](frontend/src/components/visualization/game-tree.tsx)): Already renders a single root `<svg>`. Serialize that SVG and embed in the PDF (same as above).
- **Payoff matrix** ([frontend/src/components/visualization/payoff-matrix.tsx](frontend/src/components/visualization/payoff-matrix.tsx)): HTML/CSS table. Options: (a) Build an SVG table from the same data for export (recommended for vector), or (b) Capture the matrix div with html2canvas at high scale (e.g. 300/96 * 2) and export as lossless PNG. Prefer (a) for consistency with “SVG preferred.”
- **Other custom viz** (e.g. Shapley, Strategy Simplex): Check if they use Recharts or custom SVG; if SVG, serialize. If HTML-only, same as matrix: SVG generation or high-DPI canvas capture.

**Concrete steps:**

- Add a small **export mode** or **export context** (e.g. React context or prop) so that visualization components can:
  - Use **Arial/Helvetica** for all labels, axis text, and legends (Recharts: `tick={{ fontFamily: 'Arial, Helvetica, sans-serif' }}`, etc.).
  - Optionally increase stroke width slightly for thin lines (e.g. 1px) and avoid shadows so that when rendered to PDF (or to 300 DPI PNG) lines stay sharp.
- For SVG embedding in PDF: add a dependency (e.g. `svg2pdf.js`) and, per chart, get SVG string → convert to image (SVG or PNG) → add to jsPDF with correct size and position. Ensure viewBox/dimensions are preserved so no clipping.
- Fallback for any chart that cannot be exported as vector: render that chart in a fixed-size container (e.g. 1200px width), capture with html2canvas at scale such that effective resolution is ≥300 DPI (e.g. scale = 300/96 ≈ 3.125, or 4 for safety), export as PNG with `encoderOptions` for lossless (or minimal loss), then add to PDF.

---

## 4. Typography and rendering standards

- **Fonts:** Use only **Arial, Helvetica, sans-serif** for:
  - All headings, labels, axis text, table text, and annotations in the export preview and in the generated PDF.
- **Where to set:** In the Export Document Preview wrapper (e.g. `fontFamily: 'Arial, Helvetica, sans-serif'` on the root of the preview), and in every visualization when in “export” mode (Recharts label/tick props, GameTree text elements, PayoffMatrix/SVG table text).
- **Anti-aliasing:** To reduce blur on text and thin lines in PDF and other exports:
  - In the export preview container (and when capturing for PDF), apply CSS: `-webkit-font-smoothing: none;` and `-moz-osx-font-smoothing: unset;` (or grayscale). This applies to the DOM that is either printed or captured.
  - For charts: avoid soft shadows and heavy blur; use 1px strokes and solid fills so that SVG or high-DPI PNG stays crisp when embedded in the PDF.

---

## 5. Export pipeline architecture

**High-level flow:**

```mermaid
flowchart LR
  A[Export Document Preview] --> B[Same DOM used for preview and PDF]
  B --> C[Collect sections + charts]
  C --> D[Charts: SVG or high-DPI PNG]
  D --> E[jsPDF multi-page]
  E --> F[PDF file]
```



- **Single source of truth:** One React tree (Export Document Preview) renders the full report. The on-screen preview is that tree. PDF generation uses the same tree (or a headless clone) so content cannot diverge.
- **PDF generation method (client-side, recommended first step):**
  1. Ensure the Export Document Preview is mounted and fully rendered (all visualizations expanded and painted).
  2. Option A – Section-by-section capture: For each section (header, classification, recommendation, each chart, explanation, footer), either (i) get SVG from chart nodes and add to jsPDF via svg2pdf, or (ii) run html2canvas on that section’s div with scale ≥ 300/96 and add the resulting PNG to jsPDF. Add new pages as needed; respect margins and avoid clipping.
  3. Option B – Full-document capture: Render the preview in a fixed width (e.g. A4 width in px), then use html2canvas with high scale (e.g. 4) for the entire scrollable area, split the long canvas into page-sized chunks, add each chunk to a jsPDF page. This is simpler but less flexible for per-chart SVG and may increase memory; can be a first iteration then refine to Option A.
  4. Set jsPDF to use A4, with consistent margins (e.g. 10–15 mm). Ensure page breaks fall between sections or between chart and text where possible.
- **Backend (optional later):** Add a route, e.g. `POST /analyze/{id}/export/pdf` or `GET /analyze/{id}/export/pdf`, that accepts analysis ID (or body with analysis payload), fetches analysis, renders HTML server-side (e.g. Puppeteer/Playwright or a headless React render) with the same structure as Export Document Preview, then generates PDF (Puppeteer PDF or similar). This gives consistent fonts and layout across clients and allows 300 DPI or vector output from a controlled environment. Not required for the first deliverable but fits “backend adjustments” in your requirements.

**Rendering strategy for charts:**

- When building the PDF, for each visualization component:
  1. Locate the DOM node (e.g. chart wrapper or SVG).
  2. If it’s an SVG (Recharts, GameTree): serialize `outerHTML`, convert to PDF-compatible image (SVG data URL → jsPDF with svg2pdf, or SVG → canvas → PNG at 300 DPI) and add to the current (or new) page with correct dimensions.
  3. If it’s HTML (e.g. matrix): either generate SVG from data and use step 2, or html2canvas at scale 4 (≈300 DPI) and add PNG.
  4. Set chart dimensions in the PDF so that aspect ratio is preserved and no clipping occurs (use viewBox or computed width/height).

**Other formats (JSON, Markdown):**

- JSON/Markdown already exist ([frontend/src/lib/export.ts](frontend/src/lib/export.ts)). Keep them; optionally add a short “Export contains: …” note in the UI. No need to embed charts in JSON/Markdown; the requirement for “all export formats professional” applies mainly to PDF. JSON and Markdown can stay as-is with optional minor copy/formatting improvements.

---

## 6. Required file and dependency changes

**Frontend:**

- New: `export-document-preview.tsx` – full report view (classification, recommendation, all viz, explanation, metadata) with Arial/Helvetica and export-friendly styles; used as preview and as source for PDF.
- Update: `export-page-content.tsx` – layout, “What’s in this export,” use new preview; wire PDF to new pipeline.
- Update: `lib/export.ts` – replace current html2canvas-on-div with multi-page PDF logic: either section-by-section (SVG + html2canvas for non-SVG) or full-document capture with page splitting; use Arial/Helvetica and 300 DPI or SVG for charts.
- Update: Visualization components (payoff-chart, pareto-frontier, game-tree, payoff-matrix, strategy-timeline, bid-strategy-chart, shapley-breakdown, strategy-simplex) to accept an “export” or “print” mode (prop or context) and, when set, use Arial/Helvetica for all text and avoid anti-aliasing where applicable.
- Optional: Add `svg2pdf.js` (or equivalent) for embedding SVG into jsPDF.
- Deprecate or remove current `pdf-preview.tsx` once the new component covers its content and more.

**Backend (optional for v1):**

- No strict requirement for the first deliverable. If desired later: new route (e.g. `GET /analyze/{id}/export/pdf`) that returns a PDF using the same content model; implementation could use a headless browser or a Python PDF library with an HTML template mirroring the Export Document Preview structure.

---

## 7. Quality assurance checklist

- Export page matches recommendation/results tab style (layout, spacing, Container).
- “What’s in this export” is visible and accurately lists classification, recommendation, all visualizations, explanation, metadata.
- Preview shows the full report in the same order as the PDF (all viz expanded).
- PDF contains every visualization type that appeared on the results page for that analysis (matrix, bar, game tree, Pareto, timeline, simplex, Shapley, bid strategy as applicable).
- PDF contains recommendation, classification, explanation, and metadata; no layout shifts or clipping.
- All text in preview and PDF uses Arial/Helvetica; no generic sans-serif fallback inconsistency.
- Charts: vector (SVG) embedded where possible; otherwise PNG at ≥300 DPI, lossless.
- No anti-aliasing blur on text and thin lines (font-smoothing disabled in export preview; charts with 1px strokes, no soft shadows).
- Margins and page breaks in PDF are consistent; multi-page works without content cut off.
- JSON and Markdown exports still work; PDF download uses the new pipeline and matches the preview.

---

## 8. Implementation order (suggested)

1. Add export context/prop and Arial/Helvetica + export-mode behavior to visualization components.
2. Implement Export Document Preview (full report with all sections and all viz expanded).
3. Redesign export page layout and copy; replace current preview with Export Document Preview.
4. Implement new PDF pipeline (section-by-section or full-document with page split): SVG extraction for Recharts/GameTree, high-DPI PNG for matrix/HTML; multi-page jsPDF with margins.
5. Apply font-smoothing and thin-line rules to preview and PDF.
6. QA: compare results page vs preview vs PDF for several game types (with matrix, bar, tree, Pareto, etc.) and fix omissions or clipping.
7. Optional: Backend PDF route and/or SVG table for PayoffMatrix for full vector support.

This plan delivers a professional export page, a WYSIWYG preview, and an institutional-quality PDF that includes all visualizations and follows financial-reporting standards (fonts, vector/300 DPI, sharp text and lines).