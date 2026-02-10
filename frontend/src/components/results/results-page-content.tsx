"use client";

import * as React from "react";
import Link from "next/link";
import { motion, useInView } from "framer-motion";
import { Header } from "@/components/layout/header";
import { Container } from "@/components/layout/container";
import { RecommendationCard } from "@/components/results/recommendation-card";
import { GameTypeBadge } from "@/components/results/game-type-badge";
import { ExplanationPanel } from "@/components/results/explanation-panel";
import { AssumptionSliders } from "@/components/results/assumption-sliders";
import { VisualizationTabs } from "@/components/visualization/visualization-tabs";
import { InlineExportMenu } from "@/components/export/inline-export-menu";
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
import { LAYOUT } from "@/lib/constants";
import { sectionReveal } from "@/lib/animations";
import { ArrowLeft } from "lucide-react";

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

  const headerContent = (
    <div className="h-full flex items-center justify-between px-4 w-full">
      <Button variant="ghost" size="icon" asChild>
        <Link href="/">
          <ArrowLeft className="h-5 w-5" />
        </Link>
      </Button>
      <span className="font-semibold text-foreground">Wraith</span>
      {data ? (
        <InlineExportMenu sessionId={sessionId} data={data} />
      ) : (
        <div className="w-10" />
      )}
    </div>
  );

  if (loading) {
    return (
      <div className="min-h-screen bg-background">
        <Header>{headerContent}</Header>
        <main className="pt-[64px]">
          <Container className="py-8 max-w-4xl mx-auto space-y-6">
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
        <Header>{headerContent}</Header>
        <main className="pt-[64px]">
          <Container className="py-12 max-w-md mx-auto text-center space-y-4">
            <p className="text-foreground-muted">{error}</p>
            <Button onClick={fetchAnalysis}>Retry</Button>
          </Container>
        </main>
      </div>
    );
  }

  if (!data) return null;

  const {
    classification,
    solution,
    explanation,
    interactive_params,
    visualization,
    metadata,
  } = data;

  return (
    <div className="min-h-screen bg-background">
      <Header>{headerContent}</Header>
      <main className="pt-[64px]" style={{ paddingTop: LAYOUT.headerHeight + 16 }}>
        <Container className="py-8 max-w-4xl mx-auto space-y-10">

          {/* Section 1: Recommendation (full-width hero) */}
          <RevealSection>
            <div className="flex items-center gap-3 mb-4">
              <GameTypeBadge
                gameType={classification.primary_classification}
                confidence={classification.confidence}
                description={classification.reasoning}
              />
            </div>
            <RecommendationCard
              recommendation={solution.recommended_strategy}
              outcome={solution.expected_outcome}
              confidence={classification.confidence}
              isVerified={metadata.verification_passed}
              equilibrium={solution.equilibrium}
            />
          </RevealSection>

          {/* Section 2: Visualizations (full-width) */}
          <RevealSection>
            <h2 className="text-lg font-semibold text-foreground mb-4 flex items-center gap-2">
              <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-primary/10 text-primary text-xs font-bold">2</span>
              Visualizations
            </h2>
            <VisualizationTabs
              data={visualization}
              equilibrium={solution.equilibrium}
            />
          </RevealSection>

          {/* Section 3: Explanation (all sections expanded) */}
          <RevealSection>
            <h2 className="text-lg font-semibold text-foreground mb-4 flex items-center gap-2">
              <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-primary/10 text-primary text-xs font-bold">3</span>
              Analysis
            </h2>
            <ExplanationPanel
              reasoning={explanation.reasoning}
              tradeoffs={explanation.tradeoffs}
              assumptions={explanation.assumptions}
            />
          </RevealSection>

          {/* Section 4: What-if Explorer */}
          <RevealSection>
            <h2 className="text-lg font-semibold text-foreground mb-2 flex items-center gap-2">
              <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-primary/10 text-primary text-xs font-bold">4</span>
              What-if Explorer
            </h2>
            <p className="text-sm text-foreground-muted mb-4">
              Change an assumption and see how the outcome shifts.
            </p>
            <AssumptionSliders
              key={data.analysis_id}
              parameters={interactive_params}
              onRefine={handleRefine}
              isRefining={refining}
              previousEquilibrium={previousEquilibrium}
              currentEquilibrium={solution.equilibrium}
            />
          </RevealSection>

        </Container>
      </main>
    </div>
  );
}
