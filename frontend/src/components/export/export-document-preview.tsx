"use client";

import * as React from "react";
// The PDF keeps the typeface it always had; the app itself uses Space Grotesk
import "@fontsource/inter/400.css";
import "@fontsource/inter/500.css";
import "@fontsource/inter/600.css";
import "@fontsource/inter/700.css";
import { cn } from "@/lib/utils";
import type { AnalysisResult } from "@/types/analysis";
import type { ExportSections } from "@/types/export";
import { GameTypeBadge } from "@/components/results/game-type-badge";
import { RecommendationCard } from "@/components/results/recommendation-card";
import { ExplanationPanel } from "@/components/results/explanation-panel";
import { normaliseViz, renderVisualization } from "@/components/visualization/visualization-tabs";
import { PRINT_COLORS } from "@/lib/export/print-styles";

export interface ExportDocumentPreviewProps {
  data: AnalysisResult;
  sections: ExportSections;
  className?: string;
  /** When true, apply print-optimized classes (white bg, solid border) for print preview. */
  printMode?: boolean;
}

function ExportSection({
  title,
  children,
  printMode,
}: {
  title: string;
  children: React.ReactNode;
  printMode?: boolean;
}) {
  return (
    <section className="space-y-3">
      <h2
        className={cn("text-sm font-semibold uppercase tracking-wider", !printMode && "text-foreground-muted")}
        style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}
      >
        {title}
      </h2>
      {children}
    </section>
  );
}

export const ExportDocumentPreview = React.forwardRef<
  HTMLDivElement,
  ExportDocumentPreviewProps
>(function ExportDocumentPreview({ data, sections, className, printMode }, ref) {
  const vizList = normaliseViz(data.visualization ?? null, data.solution.equilibrium);
  const playerLabels =
    data.players?.length
      ? Object.fromEntries(data.players.map((p) => [p.id, p.name ?? p.id]))
      : undefined;
  // After a correction the AI's text still describes the old numbers
  const explanationStale = !!data.metadata.explanation_stale;

  return (
    <div
      ref={ref}
      className={cn(
        "rounded-xl border p-6 space-y-6",
        printMode
          ? ""
          : "bg-background-card text-foreground border-line",
        className
      )}
      style={printMode ? { backgroundColor: PRINT_COLORS.background, color: PRINT_COLORS.text.primary, borderColor: PRINT_COLORS.border, fontFamily: "Inter, system-ui, sans-serif" } : undefined}
      data-export-root
    >
      <header className={cn("border-b pb-4", printMode ? "" : "border-line")} style={printMode ? { borderColor: PRINT_COLORS.border } : undefined}>
        <h1 className={cn("text-xl font-bold", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>
          Wraith Analysis Report
        </h1>
        <p className={cn("text-sm mt-1", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
          Analysis ID: {data.analysis_id} • Generated {new Date().toLocaleDateString()}
        </p>
      </header>

      {sections.classification && (
        <ExportSection title="Classification" printMode={printMode}>
          <GameTypeBadge
            gameType={data.classification.primary_classification}
            confidence={data.classification.confidence}
            description={data.classification.reasoning}
            printMode={printMode}
          />
        </ExportSection>
      )}

      {sections.recommendation && (
        <ExportSection title="Recommendation" printMode={printMode}>
          <RecommendationCard
            recommendation={data.solution.recommended_strategy}
            outcome={data.solution.expected_outcome}
            confidence={data.classification.confidence}
            isVerified={data.metadata.verification_passed}
            verificationStatus={data.metadata.verification_status}
            verificationScope={data.metadata.verification_scope}
            solverType={data.metadata.solver_type}
            solverNote={data.metadata.solver_note}
            equilibrium={data.solution.equilibrium}
            otherEquilibria={data.solution.other_equilibria}
            caveats={explanationStale ? undefined : data.explanation.caveats}
            className="pointer-events-none"
            showVizLink={false}
            playerLabels={playerLabels}
            printMode={printMode}
          />
        </ExportSection>
      )}

      {sections.visualizations && vizList.length > 0 && (
        <ExportSection title="Visualizations" printMode={printMode}>
          <div
            className="space-y-6"
            style={printMode ? { backgroundColor: PRINT_COLORS.background, borderColor: PRINT_COLORS.border } : undefined}
          >
            {vizList.map((viz, i) => (
              <div
                key={i}
                className="w-full"
                style={{ minHeight: 300 }}
                data-export-viz
                data-viz-type={viz.type}
              >
                {renderVisualization(viz, data.solution.equilibrium, undefined, printMode)}
              </div>
            ))}
          </div>
        </ExportSection>
      )}

      {sections.explanation && (
        <ExportSection title="Explanation" printMode={printMode}>
          {explanationStale && (
            <p
              className={cn("rounded-lg border px-4 py-3 text-sm", !printMode && "border-warning/40 bg-background-card text-warning")}
              style={printMode ? { borderColor: PRINT_COLORS.accent.warning, backgroundColor: "#fef3c7", color: PRINT_COLORS.text.primary } : undefined}
            >
              This explanation was written for the numbers before your correction. The recommendation
              and charts in this report use your corrected numbers.
            </p>
          )}
          <ExplanationPanel
            summary={data.explanation.summary}
            action={data.explanation.action}
            opponent_perspective={data.explanation.opponent_perspective}
            outcome={data.explanation.outcome}
            insights={data.explanation.insights}
            caveats={data.explanation.caveats}
            assumptions={data.explanation.assumptions}
            defaultAllExpanded
            printMode={printMode}
          />
        </ExportSection>
      )}

      {sections.metadata && (
        <ExportSection title="Metadata" printMode={printMode}>
          <div className={cn("text-sm space-y-1", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
            <p>Verification: {data.metadata.verification_passed ? "Passed" : "Not verified"}</p>
            <p>Processing time: {data.metadata.processing_time_ms}ms</p>
            {data.metadata.model_used && <p>Model: {data.metadata.model_used}</p>}
          </div>
        </ExportSection>
      )}

      <footer className={cn("border-t pt-4 text-xs", !printMode && "border-line text-foreground-muted")} style={printMode ? { borderColor: PRINT_COLORS.border, color: PRINT_COLORS.text.muted } : undefined}>
        Generated by Wraith • wraith-strategies.vercel.app
      </footer>
    </div>
  );
});
