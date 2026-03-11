# Frontend dev memory analysis (last 6 commits)

## Summary

High memory in `make dev` / `next dev` comes from (1) **Turbopack + Next 16** keeping a large module graph and caches in memory, and (2) **recent frontend changes** that pull in heavy PDF and visualization code early, so more stays resident in dev.

## Last 6 commits and impact

| Commit | Frontend changes | Memory relevance |
|--------|------------------|------------------|
| **8d6f235** Complete Supabase integration | PDF export with **Web Worker** (pdf-worker.ts), **pdf-generator.ts** (html2canvas, jsPDF, canvas pooling), export-page-content uses `exportToPDFViaWorker` | **High.** Export page imports `@/lib/export` which statically imports **pdf-generator**. That pulls in SVG extraction, canvas pool, and capture logic. html2canvas/jsPDF are dynamic but the rest of the module is loaded as soon as the export route is used. Worker + high-DPI canvases and blobs add more memory when user exports. |
| **8a73179** Refactor frontend components | recommendation-card, **game-tree**, **pareto-frontier**, **payoff-matrix**, tooltips, equilibrium highlighting | **Medium.** More component state, Framer Motion, and Radix tooltips. Heavier visualization trees and charts stay mounted; more code in the dev bundle. |
| **8090aad** CI / testing | Jest, @testing-library/user-event, test files | **Low.** DevDependencies and tests are not loaded by `next dev`. |
| **acc4954** LLM / Makefile | frontend/package-lock.json only | **Low.** |
| **143c949** Test coverage | Jest config, many component tests | **Low.** Not loaded in dev. |
| **bf74eac** Env / security | Refactor scenario input, validation, layout | **Low–medium.** More components but no single heavy dependency. |

## Root causes

1. **Turbopack (Next 16)**  
   `next dev` uses Turbopack by default. It keeps a large in-memory module graph and caches. That alone can use hundreds of MB and is a known source of high dev memory (e.g. [next.js#66326](https://github.com/vercel/next.js/issues/66326)).

2. **Eager PDF export path (8d6f235)**  
   - `export-page-content.tsx` does a top-level `import { exportToPDFViaWorker, ... } from "@/lib/export"`.  
   - `@/lib/export` imports `generatePdf` and `captureToPdfPayload` from `@/lib/export/pdf-generator`.  
   - So **pdf-generator** (SVG extraction, canvas pool, quality presets, capture flow) loads as soon as the export page is loaded, even if the user never clicks Export.  
   - In dev, Turbopack keeps that module and its dependencies resident.  
   - When the user does export: **html2canvas** (clones DOM, renders at scale) and **jsPDF** run; the worker gets a large image blob and builds the PDF. That creates a short-lived memory spike; the main ongoing cost is still the early load of the PDF pipeline.

3. **Heavier results/visualization (8a73179)**  
   - More interactive behavior (equilibrium highlighting, tooltips) and heavier visualization components (game-tree, pareto-frontier, payoff-matrix) increase the amount of code and state in the app.  
   - This increases bundle size and dev memory somewhat; it is secondary to the PDF path and Turbopack.

## Recommendations

1. **Lazy-load the PDF export path**  
   - Do not statically import `exportToPDFViaWorker` / `captureToPdfPayload` / `generatePdf` on the export page.  
   - Use `next/dynamic` or `React.lazy` + dynamic `import()` so the **export** module and **pdf-generator** (and worker) load only when the user opens the export UI or clicks Export.  
   - This keeps the heaviest code out of the initial dev bundle and reduces resident memory during normal navigation.

2. **Optional: use webpack for dev**  
   - If memory is still too high, run dev with webpack: `next dev --webpack`.  
   - Add a script in package.json, e.g. `"dev:webpack": "next dev --webpack"`, and use it when needed.  
   - Webpack can use less memory in some setups; Turbopack is the default and may use more in others.

3. **Cap Node heap in dev**  
   - To avoid runaway memory: `NODE_OPTIONS=--max-old-space-size=4096` (or 8192) when running `next dev`, e.g. in the `dev` script or in `make dev` / start-dev.ps1.  
   - This does not reduce usage but prevents one process from taking all RAM.

4. **Leave PDF worker as-is**  
   - The worker is correctly terminated after use (`worker.terminate()`).  
   - No change needed there for memory; the gain is from loading the PDF path only when needed.

## Changes made (implementation)

1. **Lazy-load PDF export**  
   - Added `frontend/src/lib/export-pdf.ts` with `exportToPDF` and `exportToPDFViaWorker` (moved from `export.ts`).  
   - `export.ts` no longer imports `pdf-generator` at runtime; it only re-exports the `PdfQualityPreset` type.  
   - `export-page-content.tsx` now does `const { exportToPDFViaWorker } = await import("@/lib/export-pdf")` inside `handlePdfExport`, so the PDF pipeline (pdf-generator, html2canvas, jsPDF, worker) loads only when the user clicks "Download PDF".  
   - Visiting the export page or using JSON/Markdown export no longer pulls in the heavy PDF code.

2. **Webpack dev option (lower RAM)**  
   - Added `"dev:webpack": "next dev --webpack"` in `frontend/package.json`.  
   - Added `make dev-webpack` (Windows: runs `scripts/start-dev-webpack.ps1` for backend + frontend with webpack).  
   - Run `make dev-webpack` instead of `make dev` to use webpack for the frontend and compare RAM in Task Manager.  
   - Frontend-only: from `frontend/` run `npm run dev:webpack`.

## Verification

- After lazy-loading the PDF path: open the app, go to results, then to export; confirm PDF export still works and that the export route does not pull in pdf-generator until "Download PDF" is clicked (e.g. via network tab for JS chunks).  
- Run `make dev` (or `npm run dev`) and, if needed, `npm run dev:webpack`; compare process memory (e.g. Task Manager) after loading the home, results, and export pages.
