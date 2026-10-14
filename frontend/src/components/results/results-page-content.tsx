"use client";

import * as React from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { motion, useInView, AnimatePresence } from "framer-motion";
import { Container } from "@/components/layout/container";
import { RecommendationCard } from "@/components/results/recommendation-card";
import { GameTypeBadge } from "@/components/results/game-type-badge";
import { ExplanationPanel } from "@/components/results/explanation-panel";
import { AssumptionSliders } from "@/components/results/assumption-sliders";
import { ReadingPanel } from "@/components/results/reading-panel";
import { InlineExportMenu } from "@/components/export/inline-export-menu";

const VisualizationTabs = dynamic(
  () =>
    import("@/components/visualization/visualization-tabs").then((m) => ({
      default: m.VisualizationTabs,
    })),
  { ssr: false }
);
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
  correctReading,
  getCachedAnalysis,
  cacheAnalysis,
  invalidateCache,
  ApiError,
} from "@/lib/api";
import { toast } from "@/hooks/use-toast";
import type { AnalysisResult, EquilibriumResult } from "@/types/analysis";
import { sectionReveal, fadeIn, heroEntrance, highlightPulse } from "@/lib/animations";
import { GlassCard } from "@/components/ui/glass-card";
import { ArrowLeft, AlertTriangle, X } from "lucide-react";

interface ResultsPageContentProps {
  sessionId: string;
}

// ---------------------------------------------------------------------------
// What-If compatibility info (Game Compatibility Matrix)
// ---------------------------------------------------------------------------

const _FULL_COMPAT = new Set([
  "prisoners_dilemma","chicken","stag_hunt","battle_of_sexes","matching_pennies",
  "deadlock","harmony","coordination","public_goods","tragedy_of_commons",
  "volunteer_dilemma","minority_game","first_price_auction","second_price_auction",
  "all_pay_auction","common_value_auction","coalition_game","cost_sharing_game",
  "voting_game","nash_bargaining","ultimatum_game","alternating_offers",
  "divide_dollar","kalai_smorodinsky",
]);

const _PARTIAL_COMPAT = new Set([
  "stackelberg","entry_deterrence","trust_game","centipede",
  "beer_quiche","job_market_signaling","cheap_talk",
  "repeated_prisoners_dilemma","grim_trigger","tit_for_tat","forgiving_tit_for_tat",
]);

const _SIGNALING = new Set(["beer_quiche","job_market_signaling","cheap_talk"]);
const _REPEATED  = new Set(["repeated_prisoners_dilemma","grim_trigger","tit_for_tat","forgiving_tit_for_tat"]);

interface CompatInfo {
  level: "full" | "partial" | "limited";
  badge: string;
  badgeColor: string;
  limitation: string;
  nextStep: string;
}

function getCompatInfo(gameType: string): CompatInfo {
  if (_FULL_COMPAT.has(gameType)) {
    return {
      level: "full",
      badge: "Fully compatible",
      badgeColor: "text-emerald-400",
      limitation:
        "Adjusting sliders will fully recalculate the recommended strategy. Results are accurate and consistent with your changes.",
      nextStep:
        "Try scaling payoffs to see how higher or lower stakes affect the outcome. Adjust backup options to shift bargaining leverage. For bigger changes like different players, start a new analysis.",
    };
  }
  if (_SIGNALING.has(gameType)) {
    return {
      level: "partial",
      badge: "Partial support",
      badgeColor: "text-amber-400",
      limitation:
        "Payoff changes recalculate correctly, but you cannot change what signals are available or add new player types here.",
      nextStep:
        "Scale payoffs to see how incentives shift. For a different signaling structure, describe the new setup in a fresh scenario.",
    };
  }
  if (_REPEATED.has(gameType)) {
    return {
      level: "partial",
      badge: "Partial support",
      badgeColor: "text-amber-400",
      limitation:
        "Changes apply to each round individually. Long-term cooperation dynamics across many rounds are not recalculated here.",
      nextStep:
        "Try the discount factor to explore when cooperation becomes worthwhile. For complex multi-round strategies, describe them in your scenario text.",
    };
  }
  if (_PARTIAL_COMPAT.has(gameType)) {
    return {
      level: "partial",
      badge: "Partial support",
      badgeColor: "text-amber-400",
      limitation:
        "Payoff changes recalculate the result, but the sequence of moves and available choices remain fixed.",
      nextStep:
        "Scale payoffs to find key thresholds. To model different choices or move order, start a new analysis.",
    };
  }
  return {
    level: "limited",
    badge: "Limited support",
    badgeColor: "text-red-400",
    limitation:
        "For this game type, slider adjustments may only approximate the true impact. Results should be treated as rough estimates.",
      nextStep:
        "For accurate results, start a new analysis with your updated assumptions described in the scenario text.",
  };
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
  const [correcting, setCorrecting] = React.useState(false);
  const [vizCount, setVizCount] = React.useState<{ visible: number; total: number } | null>(null);
  const [highlightRecommendation, setHighlightRecommendation] = React.useState(false);
  const [highlightedEquilibrium, setHighlightedEquilibrium] = React.useState<EquilibriumResult | null>(null);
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
      if (e instanceof ApiError && e.status === 404) {
        setError("This analysis has expired. Please run a new analysis.");
      } else {
        setError(e instanceof Error ? e.message : "Something went wrong");
      }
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

  const handleCorrectReading = async (values: Record<string, number>) => {
    setCorrecting(true);
    if (data?.solution.equilibrium) {
      setPreviousEquilibrium(data.solution.equilibrium);
    }
    try {
      const json = await correctReading(sessionId, values);
      if (json.visualization && !Array.isArray(json.visualization)) {
        json.visualization = [json.visualization];
      }
      invalidateCache(sessionId);
      cacheAnalysis(json);
      setData(json);
      setHighlightRecommendation(true);
      setTimeout(() => setHighlightRecommendation(false), 2000);
      toast({
        title: "Re-solved with your numbers",
        description: "The recommendation and charts now use your corrected values.",
      });
    } catch (e) {
      toast({
        variant: "destructive",
        title: "Couldn't re-solve",
        description: e instanceof Error && e.message ? e.message : "Your previous results are still shown.",
      });
    } finally {
      setCorrecting(false);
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
    const isExpired = error === "This analysis has expired. Please run a new analysis.";
    return (
      <div className="min-h-screen bg-background">
        <main className="pt-12">
          <Container className="py-12 max-w-md mx-auto text-center space-y-4">
            <p className="text-foreground-muted">{error}</p>
            <div className="flex flex-wrap justify-center gap-2">
              {isExpired ? (
                <Button asChild>
                  <Link href="/">Start New Analysis</Link>
                </Button>
              ) : (
                <Button onClick={fetchAnalysis}>Retry</Button>
              )}
              {!isExpired && (
                <Button variant="outline" asChild>
                  <Link href="/">Back to Home</Link>
                </Button>
              )}
            </div>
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
  const playerLabels =
    data.players?.length ?
      Object.fromEntries(data.players.map((p) => [p.id, p.name ?? p.id])) :
      undefined;

  return (
    <div className="min-h-screen bg-background">
      {/* Sticky navigation header; hide What-if nav item when no adjustable params */}
      <StickyNav
        classification={classification}
        confidence={classification.confidence}
        showWhatIf={Object.keys(interactive_params).length > 0}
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

      <main className="pt-14 sm:pt-12">
        <AnimatePresence mode="wait">
          <motion.div
            key="content"
            initial="hidden"
            animate="visible"
            variants={fadeIn}
          >
            <Container className="py-8 max-w-4xl mx-auto space-y-10 pt-14 scroll-mt-20">
              <h1 className="text-lg sm:text-xl font-semibold text-foreground mb-2">
                Analysis Results
              </h1>

              {/* Section 1: Recommendation (full-width hero) */}
              <RevealSection>
                <div id="section-1" className="scroll-mt-24 sm:scroll-mt-20">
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
                      solverType={metadata.solver_type}
                      solverNote={metadata.solver_note}
                      equilibrium={solution.equilibrium}
                      caveats={metadata.explanation_stale ? undefined : explanation.caveats}
                      playerLabels={playerLabels}
                      onEquilibriumHover={setHighlightedEquilibrium}
                      otherEquilibria={solution.other_equilibria}
                      equilibriumNote={solution.equilibrium_note}
                    />
                  </motion.div>
                  {data.reading && data.reading.entries.length > 0 && (
                    <ReadingPanel
                      className="mt-4"
                      reading={data.reading}
                      onCorrect={handleCorrectReading}
                      isCorrecting={correcting}
                      edited={metadata.reading_edited}
                    />
                  )}
                </div>
              </RevealSection>

              {/* Section 2: Visualizations (full-width) */}
              <RevealSection>
                <div id="section-2" className="scroll-mt-24 sm:scroll-mt-20">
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
                      highlightedEquilibrium={highlightedEquilibrium}
                      onCountChange={handleVizCountChange}
                    />
                  </section>
                </div>
              </RevealSection>

              {/* Section 3: Explanation (6 parts + Assumptions) */}
              <RevealSection>
                <div id="section-3" className="scroll-mt-24 sm:scroll-mt-20">
                  <h2 id="section-explanation" className="text-lg font-semibold text-foreground mb-4 flex items-center gap-2">
                    <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-primary/10 text-primary text-xs font-bold" aria-hidden>3</span>
                    Explanation
                  </h2>
                  {metadata.explanation_stale && (
                    <p className="mb-3 rounded-md border border-amber-500/30 bg-amber-500/5 px-3 py-2 text-xs text-amber-200">
                      This explanation was written for the numbers before your correction. The
                      recommendation and charts above use your corrected numbers.
                    </p>
                  )}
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

              {/* Section 4: Adjust assumptions — only when backend provides interactive params */}
              {Object.keys(interactive_params).length > 0 && (
                <RevealSection>
                  <div id="section-4" className="scroll-mt-24 sm:scroll-mt-20">
                    {(() => {
                      const compat = getCompatInfo(classification.primary_classification);
                      return (
                        <>
                          <h2 className="text-lg font-semibold text-foreground mb-2 flex flex-wrap items-center gap-2">
                            <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-primary/10 text-primary text-xs font-bold">4</span>
                            Adjust assumptions
                            <span className="text-xs font-normal text-primary bg-primary/10 rounded-full px-2 py-0.5">
                              {Object.keys(interactive_params).length} parameter{Object.keys(interactive_params).length !== 1 ? "s" : ""}
                            </span>
                            <span className={`text-xs font-medium ${compat.badgeColor}`}>
                              {compat.badge}
                            </span>
                          </h2>
                          <p className="text-sm text-foreground-muted mb-4">
                            Move the sliders, then click Re-analyze to see how the outcome changes.
                          </p>
                        </>
                      );
                    })()}
                    <AssumptionSliders
                      key={data.analysis_id}
                      parameters={interactive_params}
                      onRefine={handleRefine}
                      isRefining={refining}
                      previousEquilibrium={previousEquilibrium}
                      currentEquilibrium={solution.equilibrium}
                      sessionId={sessionId}
                    />
                  </div>
                </RevealSection>
              )}

            </Container>
          </motion.div>
        </AnimatePresence>
      </main>
    </div>
  );
}
