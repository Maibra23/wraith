# Visualization Strategy Redesign: Changes and Results Page Impact

This document explains the visualization strategy redesign, provides a before/after comparison, and describes how the results page was affected.

---

## 1. Overview of Changes

The redesign shifted Wraith’s visualization approach from **tool-driven** (show all views at once) to **cognition-driven** (one primary view, optional secondary and advanced). Goals:

- Reduce cognitive load by showing one main visualization by default
- Make the “recommended” outcome obvious (e.g. matrix cell label, tree path)
- Treat mixed-strategy/probability views as advanced, not default
- Remove redundant visuals (e.g. bar chart when Shapley or timeline already shows the same idea)
- Add a clear hierarchy: primary (always visible), secondary (collapsible), advanced (behind a toggle)

---

## 2. What Changed

### 2.1 Backend

| Area | Before | After |
|------|--------|--------|
| **API response** | Each visualization had `type`, `title`, `description`, `data` only | Each visualization has an optional **`priority`**: `"primary"` \| `"secondary"` \| `"advanced"` |
| **Ordering** | Visualizations appended in a fixed order per game type; first in list was default tab | Same list order, but each item is tagged with a priority so the frontend can lay them out by importance |
| **Classic 2×2** | Matrix, then Simplex (if mixed), then Bar | Matrix **primary**, Bar **secondary**, Simplex **advanced** (if mixed) |
| **Bargaining** | Pareto, Bar, Tree (for sequential) | Pareto **primary**, Bar **secondary**, Tree **advanced** (sequential only) |
| **Sequential** | Tree, Normal-form Matrix, Bar | Tree **primary**, Bar **secondary**, Normal-form Matrix **advanced** |
| **Repeated** | Timeline, Stage Matrix, Bar | Timeline **primary**, Stage Matrix **secondary**; **Bar removed** (redundant with timeline) |
| **Multi-player** | Matrix, Bar, Simplex | Matrix **primary**, Bar **secondary**, Simplex **advanced** |
| **Signaling** | Tree, Bar | Tree **primary**, Bar **secondary**; tree edges can include **belief annotations** (`belief_label`, `belief_probability`) |
| **Auction** | Bar, Simplex | Bar **primary**, Simplex **advanced** |
| **Cooperative** | Shapley, Bar | Shapley **primary**, Bar **advanced** only (no longer secondary) |

**Files:** `backend/src/models/responses.py` (Visualization + priority), `backend/src/api/visualization_builder.py` (priority assignment, ordering, redundant removal, game-tree belief fields for signaling).

### 2.2 Frontend Types

| Before | After |
|--------|--------|
| `VisualizationData`: `type`, `title?`, `description?`, `data` | Same plus **`priority?: "primary" \| "secondary" \| "advanced"`** |
| `GameTreeEdge`: `from`, `to`, `action`, `is_equilibrium_path?`, `probability?` | Same plus **`belief_label?`**, **`belief_probability?`** (for signaling) |

**File:** `frontend/src/types/analysis.ts`.

### 2.3 Visualization Component (VisualizationTabs)

| Before | After |
|--------|--------|
| **Layout** | Tabs: all visualizations as equal tabs; user switched between them | **Progressive disclosure:** one **primary** (always visible), **secondary** in a “Show more” accordion, **advanced** behind “Show advanced visualizations” |
| **Default view** | First tab (e.g. Matrix) | Only the **primary** visualization is shown by default; no tab bar |
| **Simplex label** | “Mixed Strategy” | “Probability Distribution (Advanced)” |
| **Empty state** | “No visualizations available for this analysis.” | Same message plus: “Try providing more specific payoff values or scenario details.” |
| **Callback** | None | Optional **`onCountChange(visible, total)`** so the parent can show “N of M” in the section header |

**File:** `frontend/src/components/visualization/visualization-tabs.tsx`.

### 2.4 Payoff Matrix

| Before | After |
|--------|--------|
| Equilibrium cell | Label: “Equilibrium” | Label: **“Recommended”** |
| Non-equilibrium cells | Payoffs only | **Deviation line:** e.g. “−2, −1 vs recommended” |
| Hover | Payoffs for that cell | Payoffs plus **deviation from recommended** (per player) |
| Accessibility | — | **`role="grid"`**, **`aria-label`** on grid and equilibrium cells |

**File:** `frontend/src/components/visualization/payoff-matrix.tsx`.

### 2.5 Game Tree

| Before | After |
|--------|--------|
| Edges | Action label only (and optional `probability`) | For signaling games: optional **belief label** (e.g. “P(·\|Signal)”) and **belief_probability** with color (green / yellow / red) and tooltip |
| Accessibility | — | **`role="img"`**, **`aria-label`** on SVG |

**Files:** `frontend/src/components/visualization/game-tree.tsx`, backend game-tree builder (adds belief fields for signaling).

---

## 3. Comparison: Before vs After

### 3.1 User Experience

| Aspect | Before | After |
|--------|--------|--------|
| **First thing seen** | Tab bar with 2–3 tabs (Matrix, Chart, Mixed Strategy, etc.); first tab content | Single **primary** visualization (e.g. matrix or tree) with no tabs |
| **Finding the recommendation** | User had to look at the right tab and know which view showed the equilibrium | Primary view emphasizes the recommended outcome (e.g. “Recommended” on matrix cell, path on tree) |
| **Extra views** | All views equally prominent as tabs | Secondary: one click “Show more”; advanced: “Show advanced visualizations” |
| **Mixed strategy** | Shown as a normal tab when applicable | Only under “Show advanced visualizations”, labeled “Probability Distribution (Advanced)” |
| **Repeated games** | Timeline + Stage Matrix + Bar | Timeline + Stage Matrix only; bar removed to avoid duplication |
| **Cooperative games** | Shapley + Bar as two tabs | Shapley primary; bar only in advanced |

### 3.2 Data and API

| Aspect | Before | After |
|--------|--------|--------|
| **Response shape** | `visualization: [{ type, title, description, data }]` | Same, plus **`priority`** on each item |
| **Backward compatibility** | N/A | If `priority` is missing, frontend treats first item as primary, rest as secondary |
| **Repeated games** | Backend returned timeline + matrix + bar | Backend returns timeline + matrix only (no bar) |
| **Cooperative games** | Backend returned Shapley + bar | Backend returns Shapley as primary, bar as **advanced** |
| **Signaling games** | Tree edges had `action`, optional `probability` | Edges can also have **`belief_label`**, **`belief_probability`** (backend sends placeholder when solver doesn’t) |

### 3.3 Component Architecture

| Before | After |
|--------|--------|
| **VisualizationTabs** | Rendered a `<Tabs>` with TabsList + TabsContent per visualization | Renders primary block, then (if any) a collapsible “Show more” for secondary, then (if any) “Show advanced visualizations” for advanced |
| **State** | Only internal tab state (which tab is selected) | Internal: `secondaryOpen`, `advancedOpen`; optional parent state: viz count for header badge |
| **Dependencies** | None from parent | Optional **`onCountChange(visible, total)`**; implemented with ref + stable callback to avoid re-render loops |

---

## 4. How the Results Page Was Affected

### 4.1 Layout and Content

- **Section 2 (Visualizations)**  
  - **Before:** Section title “Visualizations” and then the tabbed visualization component.  
  - **After:**  
    - Same section title.  
    - When there is more than one visualization, a **count badge** appears next to the title: **“(1 of 3)”** (or “2 of 3” after “Show more”, etc.).  
    - The section is wrapped in a **`<section aria-labelledby="section-visualizations">`** and the heading has **`id="section-visualizations"`** for accessibility.  
    - Only one visualization is visible by default (the primary); the rest are behind “Show more” or “Show advanced visualizations”.

So the results page still has the same four sections (Recommendation, Visualizations, Analysis, What-if Explorer), but the Visualizations block now reflects the new hierarchy and shows a running count of “visible of total”.

### 4.2 State and Callbacks

- **New state:**  
  - **`vizCount`**: `{ visible: number; total: number } | null`  
  - Used only to display “(N of M)” in the section header when `total > 1`.

- **New callback:**  
  - **`handleVizCountChange`**: memoized with `useCallback` so its reference is stable.  
  - It updates `vizCount` only when `visible` or `total` actually change (avoids unnecessary re-renders and, together with the ref in VisualizationTabs, prevents the “Maximum update depth exceeded” loop that occurred when an inline callback was passed).

- **Passed to VisualizationTabs:**  
  - **`onCountChange={handleVizCountChange}`**  
  - VisualizationTabs calls this when the effective “visible” count changes (e.g. user opens “Show more” or “Show advanced”), and uses a ref for the callback so the effect that reports the count does not depend on the callback reference.

### 4.3 Bug Fix: Maximum Update Depth Exceeded

- **Cause:**  
  The parent passed an inline function:  
  `onCountChange={(visible, total) => setVizCount({ visible, total })}`.  
  That created a new function every render. VisualizationTabs had a `useEffect` that depended on `onCountChange`. So: effect runs → `onCountChange` → `setVizCount` → parent re-renders → new `onCountChange` → effect runs again → infinite loop.

- **Fix:**  
  1. **Parent (results page):** Use a stable **`handleVizCountChange`** with `useCallback`, and inside it only update state when the values change (functional update comparing to previous `visible`/`total`).  
  2. **VisualizationTabs:** Keep the latest `onCountChange` in a **ref** and call that ref from the effect; dependency array is only **`[visibleCount, totalCount]`**, so the effect no longer depends on the callback reference.

So the redesign’s addition of the “(N of M)” badge and `onCountChange` led to this bug; the fix keeps the feature and stabilizes both the callback and the effect so the results page no longer triggers an infinite update loop.

### 4.4 Accessibility

- The **Visualizations** section is now a landmark with **`aria-labelledby="section-visualizations"`**.
- The section heading uses **`id="section-visualizations"`**; the numbered badge is **`aria-hidden`** so it doesn’t clutter screen reader output.
- These changes are on the results page; the visualization components themselves (matrix, tree, etc.) also gained ARIA and labels as described in section 2.

---

## 5. Summary Table: Results Page Impact

| Area | Impact |
|------|--------|
| **Section 2 title** | Can show “Visualizations (1 of 3)” (or “2 of 3”, “3 of 3”) when multiple visualizations exist |
| **Section 2 content** | Single primary visualization by default; secondary and advanced behind accordions instead of tabs |
| **State** | New `vizCount` and `handleVizCountChange`; both tuned to avoid re-render loops |
| **Semantics** | Section wrapped in `<section>` with `aria-labelledby` for the heading |
| **Stability** | Ref + stable callback fix for “Maximum update depth exceeded” when opening the results page |

---

## 6. Files Touched (Reference)

- **Backend:** `models/responses.py`, `api/visualization_builder.py`  
- **Frontend types:** `types/analysis.ts`  
- **Frontend components:** `visualization/visualization-tabs.tsx`, `visualization/payoff-matrix.tsx`, `visualization/game-tree.tsx`  
- **Results page:** `results/results-page-content.tsx`  
- **Tests:** `backend/tests/unit/test_visualization_builder.py`  
- **Docs:** This file (`docs/VISUALIZATION_STRATEGY_REDESIGN.md`).

For full coverage of which visualization is primary/secondary/advanced per game type and for the original design rationale, see the visualization strategy plan (e.g. the plan that introduced the 1-1-1 rule and narrative stages).
