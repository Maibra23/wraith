# Frontend Redesign Changelog — Direction A "Clarity Engine"

This document describes all changes made to the Wraith frontend as part of the Direction A redesign, compared to the previous state.

---

## Overview

The redesign addresses six critical issues identified in the frontend review:

1. **The 20–120 second loading void** — users saw only "Analyzing..." on a disabled button
2. **Buried recommendation** — the answer was subordinated beneath metadata in a cramped 2-column grid
3. **Triple redundant data fetch** — each page navigation re-fetched the same analysis from the backend
4. **Hidden critical sections** — Tradeoffs and Assumptions were collapsed by default
5. **Minimal animations** — Framer Motion v12 installed but only 5 trivial variants used
6. **Export required full page navigation** — leaving the results context entirely

---

## Changes by File

### `frontend/src/lib/api.ts` — Data Layer

| Aspect | Before | After |
|--------|--------|-------|
| `analyzeScenario()` return type | `Promise<{ analysis_id: string }>` | `Promise<AnalysisResult>` (full response) |
| Response handling | Discarded full response, extracted only `analysis_id` | Returns complete `AnalysisResult` and caches it |
| Session cache | None — every page mount triggered a fresh GET request | `sessionStorage` cache with `cacheAnalysis()`, `getCachedAnalysis()`, `invalidateCache()` helpers |
| Data flow | Input → POST → get ID → navigate → GET same data again → navigate to export → GET again (3 requests) | Input → POST → cache full result → navigate → read from cache (1 request) |
| `fetchWithRetry` signature | Default param `timeoutMs = TIMEOUTS.get` caused literal type constraint | Explicitly typed as `timeoutMs: number = TIMEOUTS.get` |

### `frontend/src/lib/animations.ts` — Animation System

| Aspect | Before | After |
|--------|--------|-------|
| Variant count | 5 (`fadeIn`, `slideUp`, `slideIn`, `scale`, `stagger`) | 5 core + 4 new (`pageTransition`, `sectionReveal`, `hoverLift`, `hoverGlow`, `springTransition`) |
| Stagger delay | `0.05s` (imperceptibly fast) | `0.1s` (perceptible sequential reveal) |
| Easing | Framer Motion defaults (no explicit easing) | Explicit `easeOut` on all entrance animations |
| Durations | Implicit defaults | Explicit: 0.4s fade, 0.5s slide, 0.3s scale, 0.35s page transition |
| Hover presets | None (Tailwind `hover:` only) | `hoverLift` (spring y:-4) and `hoverGlow` (box-shadow + border glow) |
| Scroll triggers | None | `sectionReveal` variant designed for `useInView` |

### `frontend/src/app/page.tsx` — Input Page

| Aspect | Before | After |
|--------|--------|-------|
| Layout | Vertical stack: Hero → Textarea → Button → Examples | Split 2-column: Left = value prop + hero, Right = textarea + button |
| Container width | `max-w-3xl` | `max-w-4xl` |
| Loading state | Button text changes to "Analyzing..." for 20–120 seconds | Full `AnalysisProgress` component replaces the form, showing animated 5-stage pipeline |
| Value proposition | None — just the hero title | 3 bullet points explaining what the tool does (strategies, visualizations, what-if analysis) |
| Examples heading | "Example scenarios" | "Try an example" |
| Framer Motion usage | None on the page itself | `fadeIn` + `slideUp` wrappers on both columns |

### `frontend/src/components/input/analysis-progress.tsx` — NEW

Animated pipeline progress indicator shown during the 20–120 second analysis wait.

- **5 stages**: Parsing scenario, Classifying game type, Computing equilibrium, Verifying solution, Generating explanation
- **Timing**: Simulated based on elapsed seconds (0s, 5s, 15s, 30s, 50s thresholds)
- **Visual**: Each stage has an icon (Lucide), active stage has pulsing rotation, completed stages show "Done"
- **Logo**: Pulsing Wraith logo at top with elapsed time counter
- **Animation**: `AnimatePresence` for description reveal, `motion.div` for stage entrance, `motion.span` for completion badges

### `frontend/src/components/input/hero-section.tsx` — Logo & Headline

| Aspect | Before | After |
|--------|--------|-------|
| Logo | Letter "W" in a blue square | Abstract decision-tree SVG (trunk, forks, leaf nodes) |
| Primary headline | "Wraith" (gradient text, 4xl–5xl) | "Strategic Decision Intelligence" (3xl–4xl, "Intelligence" in gradient) |
| Brand placement | "Wraith" as the main title | "Powered by Wraith" as a secondary line |
| Subtitle | "Strategic Decision Intelligence" (muted text) | Removed (promoted to headline) |
| Padding | `py-12` | `py-8` (tighter in split layout) |

### `frontend/src/components/input/example-templates.tsx` — Example Cards

| Aspect | Before | After |
|--------|--------|-------|
| Hover interaction | Tailwind `hover:border-zinc-600/50 hover:bg-zinc-800/60` (color only) | Added `hoverLift` spring animation: `whileHover={{ y: -4 }}` with `whileTap={{ scale: 0.97 }}` |
| Import | `scale, stagger` | `scale, stagger, hoverLift` |

### `frontend/src/components/results/results-page-content.tsx` — Results Page

| Aspect | Before | After |
|--------|--------|-------|
| Layout | 2-column grid (`lg:grid-cols-2`): left = badge + recommendation, right = visualizations | Single column (`max-w-4xl`): full-width sections in narrative order |
| Container width | `max-w-6xl` | `max-w-4xl` (focused reading width) |
| Section ordering | Badge → Recommendation → Viz (cramped) → Explanation → Sliders | Recommendation (hero) → Visualizations (full-width) → Analysis → What-if Explorer |
| Section headers | Plain `text-lg font-semibold` | Numbered badges: `<span>2</span> Visualizations` with `bg-primary/10` circles |
| Scroll animation | None | `RevealSection` wrapper using `useInView` from Framer Motion — sections animate in on scroll |
| Data fetching | Always calls `getAnalysis(sessionId)` on mount | Checks `getCachedAnalysis(sessionId)` first; only fetches if cache miss |
| Cache management | None | Caches after fetch; invalidates on refine; re-caches refined data |
| Refine error handling | `setError("Re-analysis failed.")` — replaces entire view with error page | Shows toast notification; previous results remain visible |
| Export button | `<Link href="/export/{id}">` icon in header | `InlineExportMenu` dropdown component in header |
| Unused imports | `useRouter`, `FileDown` | Removed `useRouter` (not needed); `FileDown` moved to `InlineExportMenu` |

### `frontend/src/components/export/inline-export-menu.tsx` — NEW

Dropdown menu in the results page header replacing the previous link to `/export/[id]`.

- **Trigger**: Export icon button (toggles between `FileDown` and `X` icons)
- **Options**: Download PDF (links to export page), Download JSON, Download Markdown, Copy share link
- **Share warning**: "Share links expire after ~60 minutes." shown below the share button
- **Behavior**: Click outside to close; clipboard copy with "Copied!" feedback
- **No new dependencies**: Uses native DOM event listener for outside click detection

### `frontend/src/components/results/recommendation-card.tsx` — Confidence Bar

| Aspect | Before | After |
|--------|--------|-------|
| Bar height | `h-2` (8px) | `h-4` (16px) |
| Percentage display | `text-xs` inline with "Confidence" label | `text-2xl font-bold` right-aligned, prominent |
| Bar fill | `bg-primary` (solid blue) | `bg-gradient-to-r from-primary to-blue-400` (gradient) |
| Transition | `duration-300` | `duration-700 ease-out` (slower, more visible fill animation) |
| Label layout | `flex justify-between text-xs` | `flex justify-between items-baseline` with mixed text sizes |

### `frontend/src/components/results/explanation-panel.tsx` — Section Defaults

| Aspect | Before | After |
|--------|--------|-------|
| Reasoning | `defaultOpen={true}` | `defaultOpen={true}` (unchanged) |
| Tradeoffs | `defaultOpen={false}` | `defaultOpen={true}` |
| Assumptions | `defaultOpen={false}` | `defaultOpen={true}` |

---

## Files Not Modified

The following files were intentionally left unchanged:

- `frontend/src/components/export/export-page-content.tsx` — Export page still works as a standalone route for PDF preview
- `frontend/src/components/visualization/*` — All 7 visualization components unchanged
- `frontend/src/components/results/assumption-sliders.tsx` — Slider behavior unchanged (CTA text added via parent)
- `frontend/src/components/results/game-type-badge.tsx` — Badge component unchanged (just repositioned in layout)
- `frontend/src/app/layout.tsx` — Root layout unchanged
- `frontend/src/app/globals.css` — Styles unchanged
- All backend files — Zero backend changes required

---

## Verification Results

| Check | Result |
|-------|--------|
| `next build` | Compiled successfully, 0 TypeScript errors |
| `pytest backend/tests/ -v` | 229 passed, 3 failed (pre-existing rate-limit test issue, unrelated) |
| Backward compatibility | Export page, all API types, all routes functional |
| New dependencies | None added |
