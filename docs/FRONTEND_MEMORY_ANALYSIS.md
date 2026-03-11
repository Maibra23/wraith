# Frontend dev memory analysis

## Why frontend initiation uses so much RAM (and what changed vs previous branches)

### What “previous branches” looked like

- **Initial project (commit 2a550ab):** Next **14.0.3**, React 18, no extra UI deps. `next dev` used webpack. Very small app surface → low RAM.
- **Later (e.g. 824f456, supabase-intergration):** Upgraded to Next **16.1.6**, and many heavy deps were added: **framer-motion**, **recharts**, **html2canvas**, **jspdf**, Radix UI, etc. The app grew (results, export, visualizations, tests).

So “it wasn’t the case in previous branches” is mainly about two things: (1) **Next 14 vs 16** and (2) **Turbopack + size of the app**.

### What changed that drives high RAM

1. **Next 16 and Turbopack (default for `next dev`)**  
   - In Next 16, `next dev` uses **Turbopack** by default, not webpack.  
   - Turbopack keeps a **full module graph and caches in memory** for fast HMR. That alone can use hundreds of MB; with a large app it often reaches ~1 GB or more.  
   - This is a known trade-off: [next.js#66326](https://github.com/vercel/next.js/issues/66326), [next.js#73921](https://github.com/vercel/next.js/issues/73921).  
   - **Before:** Next 14 + webpack → less kept in memory during dev. **Now:** Next 16 + Turbopack → whole app (and its dependency tree) is compiled and cached in RAM at startup.

2. **Explicit Turbopack config (commit 740749d)**  
   - `next.config.js` gained `turbopack: { root: path.resolve(__dirname) }`.  
   - That config was already present on supabase-intergration. It pins the project root for Turbopack; it doesn’t disable Turbopack. So “previous branches” that already had this (e.g. supabase-intergration) were already running Turbopack. The real jump is **Next 14 → 16** (and the switch to Turbopack as default), not this config alone.

3. **App size and heavy dependencies**  
   - The app now has many routes (home, results, export), visualizations (recharts in several components), PDF export (html2canvas, jsPDF, worker), and framer-motion across the UI.  
   - In **production**, code-splitting loads only the route you visit. In **dev**, Turbopack often builds and holds the **entire app** in memory so any route can be served and HMR can work. So “frontend initiation” = loading the dev server and its view of the whole app, not just the first page.  
   - More routes and more heavy deps → larger module graph → more RAM at init.

4. **Heavy deps present on many branches**  
   - supabase-intergration and 824f456 already had Next 16, framer-motion, recharts, html2canvas, jspdf. So if you compare **current master** to **supabase-intergration**, the dependency set is similar.  
   - The difference can still be: (a) more code/routes/components on master, (b) PDF/export pipeline pulled in eagerly before we added lazy-load (see below), (c) different Node/Next/Turbopack behavior over time.

5. **PDF/export pipeline (now partially fixed)**  
   - Previously, the export page statically imported `@/lib/export`, which imported **pdf-generator** (SVG extraction, canvas logic, etc.). So opening the export route pulled that in at init and kept it in the dev bundle.  
   - We moved PDF entry points to `@/lib/export-pdf` and load them only when the user clicks “Download PDF”. That reduces what’s loaded when you only open the export page; it does **not** change the fact that Turbopack still has the rest of the app (including recharts, framer-motion, etc.) in memory at startup.

### Summary table

| Factor | Earlier (e.g. Next 14, small app) | Current (Next 16, full app) |
|--------|------------------------------------|-----------------------------|
| Bundler in dev | Webpack | Turbopack (default) |
| What’s in memory at init | Less (smaller graph, webpack) | Full app module graph + caches |
| Heavy deps | Few or none | framer-motion, recharts, html2canvas, jspdf, Radix, etc. |
| PDF/export | N/A or smaller | Now lazy-loaded; other routes still add to graph |

So “frontend initiation uses all the RAM” comes from: **Turbopack (Next 16) keeping the whole app and its dependency tree in memory at dev startup**, plus **a much larger and heavier app** than the original Next 14 version. The PDF lazy-load helps once you’re running (and when you visit export without exporting), but it does not remove the baseline cost of Turbopack + full app.

---

## Summary (concise)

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

3. **Cap Node heap in dev (applied)**  
   - `package.json`: `dev` and `dev:webpack` use `cross-env NODE_OPTIONS=--max-old-space-size=4096` so the Node process is capped at 4096 MB. Prevents one process from taking all RAM.

4. **Leave PDF worker as-is**  
   - The worker is correctly terminated after use (`worker.terminate()`).  
   - No change needed there for memory; the gain is from loading the PDF path only when needed.

## Changes made (implementation)

1. **Node heap cap**  
   - `frontend/package.json`: `dev` and `dev:webpack` scripts run with `cross-env NODE_OPTIONS=--max-old-space-size=4096` so the Next dev process is limited to 4096 MB. Prevents runaway RAM.

2. **Lazy-load PDF export**  
   - Added `frontend/src/lib/export-pdf.ts` with `exportToPDF` and `exportToPDFViaWorker` (moved from `export.ts`).  
   - `export.ts` no longer imports `pdf-generator` at runtime; it only re-exports the `PdfQualityPreset` type.  
   - `export-page-content.tsx` does `const { exportToPDFViaWorker } = await import("@/lib/export-pdf")` inside `handlePdfExport`, so the PDF pipeline (pdf-generator, html2canvas, jsPDF, worker) loads only when the user clicks "Download PDF".  
   - Visiting the export page or using JSON/Markdown export no longer pulls in the heavy PDF code.

3. **Lazy-load modals and wizard (home page)**  
   - `frontend/src/app/page.tsx`: `GuidedWizard` and `ValidationDialog` are loaded with `next/dynamic` (ssr: false). They load only when the user opens "Need help?" or when validation runs, reducing the initial home-page bundle.

4. **Lazy-load visualizations (results page)**  
   - `frontend/src/components/results/results-page-content.tsx`: `VisualizationTabs` (recharts and all chart components) is loaded with `next/dynamic` (ssr: false). Charts load after the results shell, reducing memory at results page init.

5. **Webpack dev option (lower RAM)**  
   - `"dev:webpack": "next dev --webpack"` in `frontend/package.json`. From `frontend/` run `npm run dev:webpack` to use webpack instead of Turbopack and compare RAM.

## Verification

- After lazy-loading the PDF path: open the app, go to results, then to export; confirm PDF export still works and that the export route does not pull in pdf-generator until "Download PDF" is clicked (e.g. via network tab for JS chunks).  
- Run `make dev` (or `npm run dev`) and, if needed, `npm run dev:webpack`; compare process memory (e.g. Task Manager) after loading the home, results, and export pages.
