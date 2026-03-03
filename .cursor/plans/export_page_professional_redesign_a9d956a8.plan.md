---
name: Export Page Professional Redesign
overview: Redesign the export page with a seamless, visually engaging UI that matches the established project design (glassmorphism, dark theme, animations). Implement an interactive preview with section toggles, upgrade the PDF pipeline for high-quality multi-page output with all visualizations, and add proper loading/success states.
todos: []
---

# Export Page Redesign — Seamless & Visually Engaging

## Design Principles

This redesign aligns with the **established project aesthetic**:

- **Glassmorphism:** `GlassCard` with `bg-zinc-900/80 backdrop-blur-xl`
- **Dark theme:** Zinc-based colors, not "financial report" white
- **Animations:** Framer Motion transitions (`sectionReveal`, `hoverLift`, `fadeIn`)
- **Typography:** Keep existing font stack (no Arial/Helvetica switch)
- **Informal tone:** Conversational copy, not corporate

---

## Current State (Reference)

| Component | Location | Issue |

|-----------|----------|-------|

| Export page | `frontend/src/components/export/export-page-content.tsx` | Two-column layout, basic |

| PDF preview | `frontend/src/components/export/pdf-preview.tsx` | Text-only, no visualizations |

| PDF generation | `frontend/src/lib/export.ts` | html2canvas scale 2, single page, no charts |

| Export cards | `frontend/src/components/export/export-card.tsx` | 2x2 grid, cramped |

---

## Phase 1: Page Layout Redesign

**Goal:** Single-column, preview-dominant layout that feels seamless and intuitive.

### New Layout Structure

```
┌─────────────────────────────────────────────────────────────┐
│  ← Back                                        Export       │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Export Your Analysis                                       │
│  Create a shareable PDF, JSON, or Markdown file             │
│                                                             │
│  ┌─────────────────────────────────────────────────────────┐│
│  │  What to Include                                        ││
│  │  ─────────────────────────────────────────────────────  ││
│  │  [✓] Classification & Game Type                         ││
│  │  [✓] Recommendation                                     ││
│  │  [✓] Visualizations (3 charts)                          ││
│  │  [✓] Explanation                                        ││
│  │  [ ] Metadata & Verification                            ││
│  └─────────────────────────────────────────────────────────┘│
│                                                             │
│  ┌─────────────────────────────────────────────────────────┐│
│  │                                                         ││
│  │              [ Document Preview ]                       ││
│  │       (scrollable, matches selected sections)           ││
│  │                                                         ││
│  │  ┌─────────────────────────────────────────────────┐   ││
│  │  │  Classification: Prisoner's Dilemma (87%)       │   ││
│  │  └─────────────────────────────────────────────────┘   ││
│  │  ┌─────────────────────────────────────────────────┐   ││
│  │  │  Recommendation Card (full render)              │   ││
│  │  └─────────────────────────────────────────────────┘   ││
│  │  ┌─────────────────────────────────────────────────┐   ││
│  │  │  Payoff Matrix                                  │   ││
│  │  │  Bar Chart                                      │   ││
│  │  │  Game Tree                                      │   ││
│  │  └─────────────────────────────────────────────────┘   ││
│  │  ┌─────────────────────────────────────────────────┐   ││
│  │  │  Explanation sections...                        │   ││
│  │  └─────────────────────────────────────────────────┘   ││
│  │                                                         ││
│  └─────────────────────────────────────────────────────────┘│
│                                                             │
│  ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────┐│
│  │    PDF     │  │    JSON    │  │  Markdown  │  │ Share  ││
│  │  Download  │  │  Download  │  │  Download  │  │  Link  ││
│  │  (primary) │  │            │  │            │  │        ││
│  └────────────┘  └────────────┘  └────────────┘  └────────┘│
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### Changes to `export-page-content.tsx`

1. **Remove two-column grid** — use single column `max-w-4xl` (matches results page)
2. **Add section toggles** — checkboxes to select what to include
3. **Full-width preview** — scrollable container with max-height
4. **Horizontal export buttons** — flex row with PDF as primary CTA
5. **Add progress state** — show generation progress during PDF creation
6. **Add animations** — use existing `sectionReveal`, `fadeIn` variants

### Section Toggle State

```tsx
interface ExportSections {
  classification: boolean;
  recommendation: boolean;
  visualizations: boolean;
  explanation: boolean;
  metadata: boolean;
}

const [sections, setSections] = useState<ExportSections>({
  classification: true,
  recommendation: true,
  visualizations: true,
  explanation: true,
  metadata: false, // off by default to reduce clutter
});
```

---

## Phase 2: Export Document Preview Component

**Goal:** WYSIWYG preview that renders the exact content going into the PDF.

### New File: `frontend/src/components/export/export-document-preview.tsx`

**Structure:**

```tsx
interface ExportDocumentPreviewProps {
  data: AnalysisResult;
  sections: ExportSections;
  className?: string;
}

export function ExportDocumentPreview({ data, sections, className }: ExportDocumentPreviewProps) {
  return (
    <div
      className={cn(
        "bg-zinc-950 text-foreground rounded-xl border border-zinc-800/50",
        "p-6 space-y-6",
        className
      )}
      // This div is the capture target for PDF generation
      data-export-root
    >
      {/* Header */}
      <header className="border-b border-zinc-800/50 pb-4">
        <h1 className="text-xl font-bold text-foreground">Wraith Analysis Report</h1>
        <p className="text-sm text-foreground-muted mt-1">
          Analysis ID: {data.analysis_id} • Generated {new Date().toLocaleDateString()}
        </p>
      </header>

      {/* Classification */}
      {sections.classification && (
        <ExportSection title="Classification">
          <GameTypeBadge
            gameType={data.classification.primary_classification}
            confidence={data.classification.confidence}
            description={data.classification.reasoning}
          />
        </ExportSection>
      )}

      {/* Recommendation */}
      {sections.recommendation && (
        <ExportSection title="Recommendation">
          <RecommendationCard
            recommendation={data.solution.recommended_strategy}
            outcome={data.solution.expected_outcome}
            confidence={data.classification.confidence}
            isVerified={data.metadata.verification_passed}
            equilibrium={data.solution.equilibrium}
            // No hover effects in export mode
            className="pointer-events-none"
          />
        </ExportSection>
      )}

      {/* Visualizations — all expanded */}
      {sections.visualizations && data.visualization?.length > 0 && (
        <ExportSection title="Visualizations">
          <div className="space-y-6">
            {normalizeViz(data.visualization, data.solution.equilibrium).map((viz, i) => (
              <ExportVisualization key={i} viz={viz} equilibrium={data.solution.equilibrium} />
            ))}
          </div>
        </ExportSection>
      )}

      {/* Explanation */}
      {sections.explanation && (
        <ExportSection title="Explanation">
          <ExplanationPanel
            summary={data.explanation.summary}
            action={data.explanation.action}
            opponent_perspective={data.explanation.opponent_perspective}
            outcome={data.explanation.outcome}
            insights={data.explanation.insights}
            caveats={data.explanation.caveats}
            assumptions={data.explanation.assumptions}
          />
        </ExportSection>
      )}

      {/* Metadata */}
      {sections.metadata && (
        <ExportSection title="Metadata">
          <div className="text-sm text-foreground-muted space-y-1">
            <p>Verification: {data.metadata.verification_passed ? "Passed" : "Not verified"}</p>
            <p>Processing time: {data.metadata.processing_time_ms}ms</p>
            {data.metadata.model_used && <p>Model: {data.metadata.model_used}</p>}
          </div>
        </ExportSection>
      )}

      {/* Footer */}
      <footer className="border-t border-zinc-800/50 pt-4 text-xs text-foreground-muted">
        Generated by Wraith • wraith.app
      </footer>
    </div>
  );
}

function ExportSection({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="text-sm font-semibold uppercase tracking-wider text-foreground-muted">
        {title}
      </h2>
      {children}
    </section>
  );
}
```

### Visualization Rendering for Export

Create a helper that renders visualizations at fixed dimensions for consistent PDF output:

```tsx
function ExportVisualization({
  viz,
  equilibrium
}: {
  viz: VisualizationData;
  equilibrium?: EquilibriumResult | null;
}) {
  // Render at fixed width for consistent PDF capture
  // Reuse existing visualization components
  return (
    <div className="w-full" style={{ minHeight: 300 }}>
      {renderVisualization(viz, equilibrium)}
    </div>
  );
}
```

**Key:** Reuse existing `PayoffMatrix`, `PayoffChart`, `GameTree`, etc. — don't create separate "export" versions.

---

## Phase 3: PDF Generation Pipeline

**Goal:** High-quality multi-page PDF with all selected content.

### Update `frontend/src/lib/export.ts`

#### New Export Function

```tsx
export interface PdfExportOptions {
  sections: ExportSections;
  onProgress?: (step: string, percent: number) => void;
}

export async function exportToPDF(
  result: AnalysisResult,
  previewElement: HTMLElement | null,
  options: PdfExportOptions
): Promise<void> {
  if (!previewElement) {
    throw new Error("No element to capture");
  }

  const { onProgress } = options;

  onProgress?.("Preparing document...", 10);

  const html2canvas = (await import("html2canvas")).default;
  const { jsPDF } = await import("jspdf");

  // A4 dimensions in mm
  const pageWidth = 210;
  const pageHeight = 297;
  const margin = 15;
  const contentWidth = pageWidth - 2 * margin;
  const contentHeight = pageHeight - 2 * margin;

  onProgress?.("Capturing content...", 30);

  // High DPI capture (scale 3 = ~288 DPI)
  const canvas = await html2canvas(previewElement, {
    scale: 3,
    useCORS: true,
    logging: false,
    backgroundColor: "#09090b", // zinc-950
    windowWidth: 800, // Fixed width for consistent rendering
  });

  onProgress?.("Generating PDF...", 60);

  const imgData = canvas.toDataURL("image/png", 1.0);

  // Calculate how many pages needed
  const imgWidth = contentWidth;
  const imgHeight = (canvas.height * contentWidth) / canvas.width;
  const pageCount = Math.ceil(imgHeight / contentHeight);

  const pdf = new jsPDF({
    orientation: "portrait",
    unit: "mm",
    format: "a4",
  });

  // Multi-page handling
  for (let page = 0; page < pageCount; page++) {
    if (page > 0) {
      pdf.addPage();
    }

    const sourceY = page * (canvas.height / pageCount);
    const sourceHeight = canvas.height / pageCount;

    // Create a temporary canvas for this page slice
    const pageCanvas = document.createElement("canvas");
    pageCanvas.width = canvas.width;
    pageCanvas.height = sourceHeight;
    const ctx = pageCanvas.getContext("2d");

    if (ctx) {
      ctx.drawImage(
        canvas,
        0, sourceY, canvas.width, sourceHeight,
        0, 0, canvas.width, sourceHeight
      );

      const pageImgData = pageCanvas.toDataURL("image/png", 1.0);
      const sliceHeight = (sourceHeight * contentWidth) / canvas.width;

      pdf.addImage(pageImgData, "PNG", margin, margin, contentWidth, sliceHeight);
    }

    onProgress?.(`Creating page ${page + 1} of ${pageCount}...`, 60 + (40 * (page + 1) / pageCount));
  }

  onProgress?.("Saving...", 95);

  pdf.save(`wraith-analysis-${result.analysis_id}.pdf`);

  onProgress?.("Complete!", 100);
}
```

### Progress State in Export Page

```tsx
const [exportProgress, setExportProgress] = useState<{ step: string; percent: number } | null>(null);

const handlePdfExport = async () => {
  setExportProgress({ step: "Starting...", percent: 0 });

  try {
    await exportToPDF(data, previewRef.current, {
      sections,
      onProgress: (step, percent) => setExportProgress({ step, percent }),
    });

    toast({
      title: "PDF exported",
      description: "Your analysis has been downloaded.",
    });
  } catch (error) {
    toast({
      variant: "destructive",
      title: "Export failed",
      description: error instanceof Error ? error.message : "Something went wrong",
    });
  } finally {
    setExportProgress(null);
  }
};
```

### Progress UI Component

```tsx
{exportProgress && (
  <div className="fixed inset-0 bg-background/80 backdrop-blur-sm z-50 flex items-center justify-center">
    <GlassCard className="p-6 w-80 space-y-4">
      <h3 className="font-semibold text-foreground">Generating PDF</h3>
      <p className="text-sm text-foreground-muted">{exportProgress.step}</p>
      <div className="h-2 bg-zinc-800 rounded-full overflow-hidden">
        <motion.div
          className="h-full bg-primary rounded-full"
          initial={{ width: 0 }}
          animate={{ width: `${exportProgress.percent}%` }}
          transition={{ duration: 0.3 }}
        />
      </div>
    </GlassCard>
  </div>
)}
```

---

## Phase 4: Export Cards Redesign

**Goal:** Horizontal layout with PDF as the primary action.

### Update Export Cards Layout

```tsx
<div className="flex flex-wrap gap-3">
  {/* Primary CTA */}
  <Button
    onClick={handlePdfExport}
    disabled={!data || exportProgress !== null}
    className="flex-1 min-w-[140px] h-auto py-4 flex-col gap-2"
    size="lg"
  >
    <FileDown className="h-6 w-6" />
    <span className="font-semibold">Download PDF</span>
    <span className="text-xs opacity-70">Includes charts & diagrams</span>
  </Button>

  {/* Secondary options */}
  <div className="flex gap-3 flex-wrap">
    <Button
      variant="outline"
      onClick={() => exportToJSON(data)}
      disabled={!data}
      className="flex items-center gap-2"
    >
      <FileJson className="h-4 w-4" />
      JSON
    </Button>
    <Button
      variant="outline"
      onClick={() => exportToMarkdown(data)}
      disabled={!data}
      className="flex items-center gap-2"
    >
      <FileText className="h-4 w-4" />
      Markdown
    </Button>
    <Button
      variant="outline"
      onClick={() => setShareOpen(true)}
      disabled={!data}
      className="flex items-center gap-2"
    >
      <Share2 className="h-4 w-4" />
      Share
    </Button>
  </div>
</div>
```

---

## Phase 5: Polish & Animations

### Add Page Animations

```tsx
// In export-page-content.tsx
<motion.div
  initial="hidden"
  animate="visible"
  variants={fadeIn}
>
  <Container className="py-8 max-w-4xl mx-auto space-y-8">
    {/* Section toggles */}
    <motion.div variants={sectionReveal}>
      <SectionToggles sections={sections} onChange={setSections} />
    </motion.div>

    {/* Preview */}
    <motion.div variants={sectionReveal}>
      <ExportDocumentPreview ref={previewRef} data={data} sections={sections} />
    </motion.div>

    {/* Export buttons */}
    <motion.div variants={sectionReveal}>
      <ExportActions ... />
    </motion.div>
  </Container>
</motion.div>
```

### Section Toggle Component

```tsx
function SectionToggles({
  sections,
  onChange,
}: {
  sections: ExportSections;
  onChange: (sections: ExportSections) => void;
}) {
  const toggles: Array<{ key: keyof ExportSections; label: string; description: string }> = [
    { key: "classification", label: "Classification", description: "Game type and confidence" },
    { key: "recommendation", label: "Recommendation", description: "Strategy and expected outcome" },
    { key: "visualizations", label: "Visualizations", description: "Charts and diagrams" },
    { key: "explanation", label: "Explanation", description: "Detailed analysis" },
    { key: "metadata", label: "Metadata", description: "Verification and timing" },
  ];

  return (
    <GlassCard className="p-5">
      <h2 className="text-sm font-semibold text-foreground mb-4">What to include</h2>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        {toggles.map(({ key, label, description }) => (
          <label
            key={key}
            className={cn(
              "flex items-start gap-3 p-3 rounded-lg border cursor-pointer transition-colors",
              sections[key]
                ? "border-primary/50 bg-primary/5"
                : "border-zinc-800/50 hover:border-zinc-700/50"
            )}
          >
            <input
              type="checkbox"
              checked={sections[key]}
              onChange={(e) => onChange({ ...sections, [key]: e.target.checked })}
              className="mt-0.5 rounded border-zinc-700"
            />
            <div>
              <span className="text-sm font-medium text-foreground">{label}</span>
              <p className="text-xs text-foreground-muted">{description}</p>
            </div>
          </label>
        ))}
      </div>
    </GlassCard>
  );
}
```

---

## File Changes Summary

| File | Action | Description |

|------|--------|-------------|

| `export-page-content.tsx` | **Rewrite** | Single-column layout, section toggles, progress state, animations |

| `export-document-preview.tsx` | **Create** | New WYSIWYG preview component |

| `pdf-preview.tsx` | **Deprecate** | Replaced by export-document-preview |

| `export.ts` | **Update** | Multi-page PDF with progress callback, high DPI capture |

| `export-card.tsx` | **Keep** | May simplify or inline into page |

---

## Implementation Checklist

### Phase 1: Layout

- [ ] Update `export-page-content.tsx` with single-column layout
- [ ] Remove two-column grid
- [ ] Add section toggle state
- [ ] Add progress overlay state
- [ ] Add page animations

### Phase 2: Preview

- [ ] Create `export-document-preview.tsx`
- [ ] Render classification with `GameTypeBadge`
- [ ] Render recommendation with `RecommendationCard`
- [ ] Render all visualizations (no collapse)
- [ ] Render explanation with `ExplanationPanel`
- [ ] Add header/footer
- [ ] Connect to section toggles

### Phase 3: PDF Pipeline

- [ ] Update `exportToPDF` with progress callback
- [ ] Implement multi-page slicing
- [ ] Use scale 3 for high DPI
- [ ] Add proper error handling
- [ ] Test with all visualization types

### Phase 4: Export Actions

- [ ] Redesign export buttons as horizontal strip
- [ ] Make PDF the primary CTA
- [ ] Add progress bar during export
- [ ] Add success toast

### Phase 5: Polish

- [ ] Test on mobile
- [ ] Test with large analyses (many visualizations)
- [ ] Verify PDF looks correct (dark theme, charts readable)
- [ ] Add keyboard shortcuts (Cmd+P for PDF?)

---

## Testing Scenarios

1. **Minimal analysis** — only classification, no visualizations
2. **Full analysis** — all viz types (matrix, bar, tree, Pareto, timeline, etc.)
3. **Long explanation** — multi-page PDF test
4. **Mobile** — export should work on small screens
5. **Toggle combinations** — export only recommendation + charts

---

## Open Questions (Decide Before Starting)

1. **PDF theme:** Keep dark (`#09090b`) or add light option?

   - **Recommendation:** Keep dark to match app identity

2. **Visualization selection:** Let users pick individual charts or all-or-nothing?

   - **Recommendation:** Start with all-or-nothing toggle for simplicity

3. **Print CSS:** Add `@media print` styles for browser print?

   - **Recommendation:** Yes, low effort, nice to have

4. **Backend PDF:** Implement server-side generation?

   - **Recommendation:** Defer to v2, client-side is sufficient for now