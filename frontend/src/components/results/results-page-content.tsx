"use client";

import * as React from "react";
import Link from "next/link";
import { motion, useInView, AnimatePresence } from "framer-motion";
import { Container } from "@/components/layout/container";
import { RecommendationCard } from "@/components/results/recommendation-card";
import { GameTypeBadge } from "@/components/results/game-type-badge";
import { ExplanationPanel } from "@/components/results/explanation-panel";
import { AssumptionSliders } from "@/components/results/assumption-sliders";
import { VisualizationTabs } from "@/components/visualization/visualization-tabs";
import { InlineExportMenu } from "@/components/export/inline-export-menu";
import { StickyNav } from "@/components/results/sticky-nav";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  getAnalysis,
  refineAnalysis,
  getCachedAnalysis,
  cacheAnalysis,
  invalidateCache,
} from "@/lib/api";
import { toast } from "@/hooks/use-toast";
import type { AnalysisResult, EquilibriumResult } from "@/types/analysis";
import { sectionReveal, fadeIn, heroEntrance, highlightPulse } from "@/lib/animations";
import { GlassCard } from "@/components/ui/glass-card";
import { ArrowLeft, AlertTriangle, X } from "lucide-react";

interface ResultsPageContentProps {
  sessionId: string;
}

/** Wrapper that animates children when scrolled into view */
function RevealSection({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  const ref = React.useRef<HTMLDivElement>(null);
  const isInView = useInView(ref, { once: true, margin: "-60px" });

  return (
    <motion.div
      ref={ref}
      initial="hidden"
      animate={isInView ? "visible" : "hidden"}
      variants={sectionReveal}
      className={className}
    >
      {children}
    </motion.div>
  );
}

export function ResultsPageContent({ sessionId }: ResultsPageContentProps) {
  const [data, setData] = React.useState<AnalysisResult | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [refining, setRefining] = React.useState(false);
  const [vizCount, setVizCount] = React.useState<{ visible: number; total: number } | null>(null);
  const [highlightRecommendation, setHighlightRecommendation] = React.useState(false);
  const [warningsDismissed, setWarningsDismissed] = React.useState(false);

  // Track previous equilibrium for comparison overlay
  const [previousEquilibrium, setPreviousEquilibrium] =
    React.useState<EquilibriumResult | null>(null);

  const fetchAnalysis = React.useCallback(async () => {
    setLoading(true);
    setError(null);

    // Try sessionStorage cache first (avoids redundant fetch after analyzeScenario)
    const cached = getCachedAnalysis(sessionId);
    if (cached) {
      if (cached.visualization && !Array.isArray(cached.visualization)) {
        cached.visualization = [cached.visualization];
      }
      setData(cached);
      setLoading(false);
      return;
    }

    try {
      const json = await getAnalysis(sessionId);
      if (json.visualization && !Array.isArray(json.visualization)) {
        json.visualization = [json.visualization];
      }
      cacheAnalysis(json);
      setData(json);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  React.useEffect(() => {
    fetchAnalysis();
  }, [fetchAnalysis]);

  const handleVizCountChange = React.useCallback((visible: number, total: number) => {
    setVizCount((prev) =>
      prev?.visible === visible && prev?.total === total ? prev : { visible, total }
    );
  }, []);

  const handleRefine = async (values: Record<string, number>) => {
    setRefining(true);
    // Snapshot current equilibrium before re-analysis
    if (data?.solution.equilibrium) {
      setPreviousEquilibrium(data.solution.equilibrium);
    }
    try {
      const json = await refineAnalysis(sessionId, values);
      if (json.visualization && !Array.isArray(json.visualization)) {
        json.visualization = [json.visualization];
      }
      invalidateCache(sessionId);
      cacheAnalysis(json);
      setData(json);
      // Trigger highlight animation and success toast
      setHighlightRecommendation(true);
      setTimeout(() => setHighlightRecommendation(false), 2000);
      toast({
        title: "Analysis updated",
        description: "Results have been recalculated with your new parameters.",
      });
    } catch {
      // Keep previous results visible — show inline toast instead of replacing view
      toast({
        variant: "destructive",
        title: "Re-analysis failed",
        description: "Your previous results are still shown. Please try again.",
      });
    } finally {
      setRefining(false);
    }
  };

  const exportButton = data ? (
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger asChild>
          <div>
            <InlineExportMenu sessionId={sessionId} data={data} />
          </div>
        </TooltipTrigger>
        <TooltipContent side="bottom" className="max-w-xs">
          <p className="text-xs">Export or share results (PDF, JSON, Markdown)</p>
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  ) : null;

  if (loading) {
    return (
      <div className="min-h-screen bg-background">
        <div className="fixed top-4 left-4 z-50 pointer-events-auto">
          <Button variant="ghost" size="icon" asChild>
            <Link href="/" aria-label="Back to home">
              <ArrowLeft className="h-5 w-5" />
            </Link>
          </Button>
        </div>
        <main className="pt-12">
          <Container className="py-8 max-w-4xl mx-auto space-y-6 pt-14">
            <Skeleton className="h-48 w-full rounded-2xl" />
            <Skeleton className="h-64 w-full rounded-2xl" />
            <Skeleton className="h-40 w-full rounded-2xl" />
            <Skeleton className="h-32 w-full rounded-2xl" />
          </Container>
        </main>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen bg-background">
        <main className="pt-12">
          <Container className="py-12 max-w-md mx-auto text-center space-y-4">
            <p className="text-foreground-muted">{error}</p>
            <Button onClick={fetchAnalysis}>Retry</Button>
          </Container>
        </main>
      </div>
    );
  }

  if (!data) return null;

  const classification = data.classification ?? { primary_classification: "unknown", confidence: 0, reasoning: "" };
  const solution = data.solution ?? {
    recommended_strategy: "No recommendation available",
    expected_outcome: "Unknown",
    equilibrium: { strategies: {}, payoffs: {}, type: "none" },
  };
  const explanation = data.explanation ?? {
    summary: "",
    action: "",
    opponent_perspective: "",
    outcome: "",
    insights: "",
    caveats: "",
    assumptions: [],
  };
  const interactive_params = data.interactive_params ?? {};
  const visualization = data.visualization ?? [];
  const metadata = data.metadata ?? {
    processing_time_ms: 0,
    model_used: "",
    verification_passed: false,
    verification_status: "unknown" as const,
    verification_scope: "",
    verification_was_checked: false,
  };
  const warnings = data.warnings ?? [];

  return (
    <div className="min-h-screen bg-background">
      {/* Sticky navigation header */}
      <StickyNav
        classification={classification}
        confidence={classification.confidence}
      />

      {/* Floating controls: back + export */}
      <div className="fixed top-4 left-4 right-4 z-50 flex items-center justify-between pointer-events-none">
        <div className="pointer-events-auto">
          <Button variant="ghost" size="icon" asChild>
            <Link href="/" aria-label="Back to home">
              <ArrowLeft className="h-5 w-5" />
            </Link>
          </Button>
        </div>
        <div className="pointer-events-auto">{exportButton}</div>
      </div>

      {/* Dismissible warnings banner at top */}
      {warnings.length > 0 && !warningsDismissed && (
        <motion.div
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -20 }}
          className="fixed top-16 left-4 right-4 z-30 max-w-4xl mx-auto"
        >
          <div className="bg-amber-500/10 backdrop-blur-xl border border-amber-500/30 rounded-lg p-4 shadow-lg">
            <div className="flex items-start gap-3">
              <AlertTriangle className="h-5 w-5 text-amber-400 shrink-0 mt-0.5" />
              <div className="flex-1 min-w-0">
                <h3 className="text-sm font-semibold text-amber-400 mb-1">
                  Analysis Warnings
                </h3>
                <ul className="space-y-1">
                  {warnings.slice(0, 2).map((w, i) => (
                    <li key={i} className="text-xs text-foreground-muted">
                      {w}
                    </li>
                  ))}
                  {warnings.length > 2 && (
                    <li className="text-xs text-amber-400/70">
                      +{warnings.length - 2} more
                    </li>
                  )}
                </ul>
              </div>
              <button
                onClick={() => setWarningsDismissed(true)}
                className="shrink-0 p-1 hover:bg-amber-500/20 rounded transition-colors"
                aria-label="Dismiss warnings"
              >
                <X className="h-4 w-4 text-amber-400" />
              </button>
            </div>
          </div>
        </motion.div>
      )}

      <main className="pt-12">
        <AnimatePresence mode="wait">
          <motion.div
            key="content"
            initial="hidden"
            animate="visible"
            variants={fadeIn}
          >
            <Container className="py-8 max-w-4xl mx-auto space-y-10 pt-14">
              <h1 className="text-xl font-semibold text-foreground mb-2">
                Analysis Results
              </h1>

              {/* Section 1: Recommendation (full-width hero) */}
              <RevealSection>
                <div id="section-1">
                  <h2 className="text-lg font-semibold text-foreground mb-2 flex items-center gap-2">
                    <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-primary/10 text-primary text-xs font-bold" aria-hidden>1</span>
                    Recommendation
                  </h2>
                  <div className="flex items-center gap-3 mb-4">
                    <GameTypeBadge
                      gameType={classification.primary_classification}
                      confidence={classification.confidence}
                      description={classification.reasoning}
                    />
                  </div>
                  <motion.div
                    animate={highlightRecommendation ? "highlight" : "initial"}
                    variants={highlightPulse}
                  >
                    <RecommendationCard
                      recommendation={solution.recommended_strategy}
                      outcome={solution.expected_outcome}
                      confidence={classification.confidence}
                      isVerified={metadata.verification_passed}
                      verificationStatus={metadata.verification_status}
                      verificationScope={metadata.verification_scope}
                      equilibrium={solution.equilibrium}
                      caveats={explanation.caveats}
                    />
                  </motion.div>
                </div>
              </RevealSection>

              {/* Section 2: Visualizations (full-width) */}
              <RevealSection>
                <div id="section-2">
                  <h2 id="section-visualizations" className="text-lg font-semibold text-foreground mb-4 flex items-center gap-2">
                    <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-primary/10 text-primary text-xs font-bold" aria-hidden>2</span>
                    Visualizations
                    {vizCount != null && vizCount.total > 1 && (
                      <span className="text-sm font-normal text-foreground-muted">
                        ({vizCount.visible} of {vizCount.total})
                      </span>
                    )}
                  </h2>
                  <section aria-labelledby="section-visualizations">
                    <VisualizationTabs
                      data={visualization}
                      equilibrium={solution.equilibrium}
                      onCountChange={handleVizCountChange}
                    />
                  </section>
                </div>
              </RevealSection>

              {/* Section 3: Explanation (6 parts + Assumptions) */}
              <RevealSection>
                <div id="section-3">
                  <h2 id="section-explanation" className="text-lg font-semibold text-foreground mb-4 flex items-center gap-2">
                    <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-primary/10 text-primary text-xs font-bold" aria-hidden>3</span>
                    Explanation
                  </h2>
                  <ExplanationPanel
                    summary={explanation.summary}
                    action={explanation.action}
                    opponent_perspective={explanation.opponent_perspective}
                    outcome={explanation.outcome}
                    insights={explanation.insights}
                    caveats={explanation.caveats}
                    assumptions={explanation.assumptions}
                  />
                </div>
              </RevealSection>

              {/* Section 4: What-if Explorer */}
              <RevealSection>
                <div id="section-4">
                  <h2 className="text-lg font-semibold text-foreground mb-2 flex items-center gap-2">
                    <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-primary/10 text-primary text-xs font-bold">4</span>
                    What-if Explorer
                    {Object.keys(interactive_params).length > 0 && (
                      <span className="text-xs font-normal text-primary bg-primary/10 rounded-full px-2 py-0.5">
                        {Object.keys(interactive_params).length} parameter{Object.keys(interactive_params).length !== 1 ? "s" : ""}
                      </span>
                    )}
                  </h2>
                  {Object.keys(interactive_params).length > 0 && (
                    <p className="text-sm text-foreground-muted mb-4">
                      Change an assumption and see how the outcome shifts.
                    </p>
                  )}
                  <AssumptionSliders
                    key={data.analysis_id}
                    parameters={interactive_params}
                    onRefine={handleRefine}
                    isRefining={refining}
                    previousEquilibrium={previousEquilibrium}
                    currentEquilibrium={solution.equilibrium}
                  />
                </div>
              </RevealSection>

            </Container>
          </motion.div>
        </AnimatePresence>
      </main>
    </div>
  );
}
