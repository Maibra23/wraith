"use client";

import * as React from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { motion, useInView, useReducedMotion } from "framer-motion";
import { Container } from "@/components/layout/container";
import { Header } from "@/components/layout/header";
import { RecommendationDetails, Verdict } from "@/components/results/recommendation-card";
import { formatGameType } from "@/components/results/game-type-badge";
import { ExplanationPanel } from "@/components/results/explanation-panel";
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
  correctReading,
  getCachedAnalysis,
  cacheAnalysis,
  invalidateCache,
  ApiError,
} from "@/lib/api";
import { toast } from "@/hooks/use-toast";
import type { AnalysisResult, EquilibriumResult } from "@/types/analysis";
import { EXAMPLES_READ_ON, type SolvedExample } from "@/lib/solved-examples";
import { sectionReveal, highlightPulse } from "@/lib/animations";
import { ArrowLeft, AlertTriangle, X } from "lucide-react";

interface ResultsPageContentProps {
  sessionId: string;
  /** A result saved with the site. It is shown as it is, without asking the backend. */
  example?: SolvedExample;
}

/**
 * How many equilibria the solver found, for the line above the verdict. Null when a count would
 * mislead: other solution types have no count, and group games list the same outcome once per person.
 */
function countEquilibria(solution: AnalysisResult["solution"], solverType?: string): number | null {
  const { equilibrium } = solution;
  if (solverType === "llm_fallback" || !["nash", "minimax"].includes(equilibrium?.type ?? "")) return null;
  if (Object.keys(equilibrium.strategies ?? {}).length !== 2) return null;
  return 1 + (solution.other_equilibria?.length ?? 0);
}

function BackLink({ href = "/", children = "New situation" }: { href?: string; children?: React.ReactNode }) {
  return (
    <Link
      href={href}
      className="focus-ring flex items-center gap-1.5 rounded-sm text-sm text-foreground-muted no-underline transition-colors hover:text-foreground"
    >
      <ArrowLeft className="h-4 w-4" aria-hidden />
      {children}
    </Link>
  );
}

/** The situation behind a saved result, and where its numbers and texts come from. */
function ExampleIntro({ example }: { example: SolvedExample }) {
  return (
    <section
      aria-label="The situation"
      className="mx-auto mb-10 max-w-3xl space-y-3 rounded-2xl border border-line bg-background-card p-5"
    >
      <p className="text-sm font-semibold text-foreground">Solved example: {example.title}</p>
      <p className="text-[15px] leading-relaxed text-foreground">{example.scenario}</p>
      <p className="text-sm leading-relaxed text-foreground-muted">
        This result is saved with the site. A language model read the numbers from the text on{" "}
        {EXAMPLES_READ_ON}, and the solvers of this app calculated the answer from them. The
        explanation was prepared in advance with an AI tool.{" "}
        <Link href="/" className="focus-ring rounded-sm text-primary hover:text-primary-hover">
          Try your own situation
        </Link>
      </p>
    </section>
  );
}

/** Wrapper that animates children when scrolled into view */
function RevealSection({
  children,
  className,
  still,
}: {
  children: React.ReactNode;
  className?: string;
  /** Prerendered pages: hidden HTML from the server would stay hidden for people who turned motion off. */
  still?: boolean;
}) {
  const ref = React.useRef<HTMLDivElement>(null);
  const isInView = useInView(ref, { once: true, margin: "-60px" });
  const reducedMotion = useReducedMotion();

  if (still || reducedMotion) return <div className={className}>{children}</div>;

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

export function ResultsPageContent({ sessionId, example }: ResultsPageContentProps) {
  const [data, setData] = React.useState<AnalysisResult | null>(example?.result ?? null);
  const [loading, setLoading] = React.useState(!example);
  const [error, setError] = React.useState<string | null>(null);
  const [correcting, setCorrecting] = React.useState(false);
  const [vizCount, setVizCount] = React.useState<{ visible: number; total: number } | null>(null);
  const [highlightRecommendation, setHighlightRecommendation] = React.useState(false);
  const [highlightedEquilibrium, setHighlightedEquilibrium] = React.useState<EquilibriumResult | null>(null);
  const [warningsDismissed, setWarningsDismissed] = React.useState(false);
  const [allWarnings, setAllWarnings] = React.useState(false);
  const reducedMotion = useReducedMotion();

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
    if (!example) fetchAnalysis();
  }, [example, fetchAnalysis]);

  const handleVizCountChange = React.useCallback((visible: number, total: number) => {
    setVizCount((prev) =>
      prev?.visible === visible && prev?.total === total ? prev : { visible, total }
    );
  }, []);

  const handleCorrectReading = async (values: Record<string, number>) => {
    setCorrecting(true);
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

  const backLink = example ? <BackLink href="/examples">All examples</BackLink> : <BackLink />;
  const exportButton = data && !example ? (
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger asChild>
          <div>
            <InlineExportMenu sessionId={sessionId} data={data} />
          </div>
        </TooltipTrigger>
        <TooltipContent side="bottom" className="max-w-xs">
          <p className="text-xs">Export results (PDF, JSON)</p>
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  ) : null;

  if (loading) {
    return (
      <div className="min-h-screen bg-background board-grid">
        <Header>
          <BackLink />
        </Header>
        <main aria-busy="true">
          <Container className="pt-8 pb-16 sm:pt-12">
            <p role="status" className="sr-only">Loading the analysis</p>
            <Skeleton className="mx-auto h-48 w-full max-w-2xl rounded-2xl" />
            <div className="mx-auto mt-12 max-w-5xl space-y-6">
              <Skeleton className="h-64 w-full rounded-2xl" />
              <Skeleton className="h-40 w-full rounded-2xl" />
              <Skeleton className="h-32 w-full rounded-2xl" />
            </div>
          </Container>
        </main>
      </div>
    );
  }

  if (error) {
    const isExpired = error === "This analysis has expired. Please run a new analysis.";
    return (
      <div className="min-h-screen bg-background board-grid">
        <Header>
          <BackLink />
        </Header>
        <main>
          <Container className="py-20 text-center space-y-5">
            <h1 className="mx-auto max-w-md text-xl font-semibold text-foreground">{error}</h1>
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

  const equilibriumCount = countEquilibria(solution, metadata.solver_type);

  return (
    <div className="min-h-screen bg-background board-grid">
      <Header>
        {backLink}
        {exportButton}
      </Header>
      <StickyNav left={backLink} right={exportButton} />

      <main>
        <Container className="pt-8 pb-16 sm:pt-12">
          {example && <ExampleIntro example={example} />}

          {warnings.length > 0 && !warningsDismissed && (
            <div className="mx-auto mb-10 max-w-3xl rounded-2xl border border-warning/40 bg-background-card p-4">
              <div className="flex items-start gap-3">
                <AlertTriangle className="h-5 w-5 text-warning shrink-0 mt-0.5" aria-hidden />
                <div className="flex-1 min-w-0">
                  <h2 className="text-sm font-semibold text-warning mb-1">Analysis Warnings</h2>
                  <ul className="space-y-1 text-sm text-foreground-muted">
                    {warnings.slice(0, allWarnings ? undefined : 2).map((w, i) => (
                      <li key={i}>{w}</li>
                    ))}
                    {warnings.length > 2 && !allWarnings && (
                      <li>
                        <button
                          type="button"
                          onClick={() => setAllWarnings(true)}
                          className="focus-ring rounded-sm text-warning underline underline-offset-4"
                        >
                          Show {warnings.length - 2} more
                        </button>
                      </li>
                    )}
                  </ul>
                </div>
                <button
                  type="button"
                  onClick={() => setWarningsDismissed(true)}
                  className="focus-ring shrink-0 rounded-md p-1 text-foreground-muted transition-colors hover:text-foreground"
                  aria-label="Dismiss warnings"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}

          {/* Section 1: the verdict */}
          <section id="section-1" className="scroll-mt-20" aria-label="Recommendation">
            <p className="mb-5 text-center font-mono text-[12.5px] uppercase tracking-[1.5px] text-foreground-muted">
              {formatGameType(classification.primary_classification)}
              {equilibriumCount != null &&
                ` · ${equilibriumCount} ${equilibriumCount === 1 ? "equilibrium" : "equilibria"}`}
            </p>
            <motion.div
              animate={highlightRecommendation && !reducedMotion ? "highlight" : "initial"}
              variants={highlightPulse}
            >
              <Verdict
                recommendation={solution.recommended_strategy}
                outcome={solution.expected_outcome}
                confidence={classification.confidence}
                isVerified={metadata.verification_passed}
                verificationStatus={metadata.verification_status}
                verificationScope={metadata.verification_scope}
                solverType={metadata.solver_type}
                solverNote={metadata.solver_note}
                equilibrium={solution.equilibrium}
                equilibriumNote={solution.equilibrium_note}
                playerLabels={playerLabels}
                onEquilibriumHover={setHighlightedEquilibrium}
                gameType={classification.primary_classification}
                classificationReasoning={classification.reasoning}
              />
            </motion.div>
          </section>

          {/* Section 2: board, then the reading and the details, then the other charts */}
          <section id="section-2" className="mx-auto mt-12 max-w-5xl scroll-mt-20" aria-labelledby="section-visualizations">
            <h2 id="section-visualizations" className="mb-5 scroll-mt-20 rounded-sm text-center text-lg font-semibold text-foreground">
              Visualizations
              {vizCount != null && vizCount.total > 1 && (
                <span className="ml-2 text-sm font-normal text-foreground-muted">
                  ({vizCount.visible} of {vizCount.total})
                </span>
              )}
            </h2>
            <VisualizationTabs
              data={visualization}
              equilibrium={solution.equilibrium}
              highlightedEquilibrium={highlightedEquilibrium}
              onCountChange={handleVizCountChange}
              afterPrimary={
                <>
                  {data.reading && data.reading.entries.length > 0 && (
                    <ReadingPanel
                      reading={data.reading}
                      onCorrect={example ? undefined : handleCorrectReading}
                      isCorrecting={correcting}
                      edited={metadata.reading_edited}
                    />
                  )}
                  <RecommendationDetails
                    outcome={solution.expected_outcome}
                    confidence={classification.confidence}
                    equilibrium={solution.equilibrium}
                    otherEquilibria={solution.other_equilibria}
                    caveats={metadata.explanation_stale ? undefined : explanation.caveats}
                    playerLabels={playerLabels}
                    showVizLink={visualization.length > 0}
                  />
                </>
              }
            />
          </section>

          {/* Section 3: Explanation (6 parts + Assumptions) */}
          <RevealSection className="mx-auto mt-14 max-w-5xl" still={!!example}>
            <section id="section-3" className="scroll-mt-20" aria-labelledby="section-explanation">
              <h2 id="section-explanation" className="mb-4 text-lg font-semibold text-foreground">
                Explanation
              </h2>
              {metadata.explanation_stale && (
                <p className="mb-3 rounded-lg border border-warning/40 bg-background-card px-4 py-3 text-sm text-warning">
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
            </section>
          </RevealSection>
        </Container>
      </main>
    </div>
  );
}
