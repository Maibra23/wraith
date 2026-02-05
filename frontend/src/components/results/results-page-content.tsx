"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Header } from "@/components/layout/header";
import { Container } from "@/components/layout/container";
import { RecommendationCard } from "@/components/results/recommendation-card";
import { GameTypeBadge } from "@/components/results/game-type-badge";
import { ExplanationPanel } from "@/components/results/explanation-panel";
import { AssumptionSliders } from "@/components/results/assumption-sliders";
import { VisualizationTabs } from "@/components/visualization/visualization-tabs";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { getAnalysis, refineAnalysis } from "@/lib/api";
import type { AnalysisResult, EquilibriumResult } from "@/types/analysis";
import { LAYOUT } from "@/lib/constants";
import { ArrowLeft, FileDown } from "lucide-react";

interface ResultsPageContentProps {
  sessionId: string;
}

export function ResultsPageContent({ sessionId }: ResultsPageContentProps) {
  const router = useRouter();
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
    try {
      const res = await getAnalysis(sessionId);
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail ?? err.message ?? "Failed to load analysis");
      }
      const json = await res.json();

      // Normalise: if backend sends single visualization object, wrap in array
      if (json.visualization && !Array.isArray(json.visualization)) {
        json.visualization = [json.visualization];
      }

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
      const res = await refineAnalysis(sessionId, values);
      if (!res.ok) throw new Error("Refine failed");
      const json = await res.json();

      // Normalise visualization array
      if (json.visualization && !Array.isArray(json.visualization)) {
        json.visualization = [json.visualization];
      }

      setData(json);
    } catch {
      setError("Re-analysis failed. Please try again.");
    } finally {
      setRefining(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-background">
        <Header>
          <div className="h-full flex items-center justify-between px-4 w-full">
            <Button variant="ghost" size="icon" asChild>
              <Link href="/">
                <ArrowLeft className="h-5 w-5" />
              </Link>
            </Button>
            <span className="font-semibold text-foreground">Wraith</span>
            <Button variant="ghost" size="icon" asChild>
              <Link href={`/export/${sessionId}`}>
                <FileDown className="h-5 w-5" />
              </Link>
            </Button>
          </div>
        </Header>
        <main className="pt-[64px]">
          <Container className="py-8 max-w-6xl mx-auto space-y-6">
            <Skeleton className="h-48 w-full rounded-2xl" />
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Skeleton className="h-64 rounded-2xl" />
              <Skeleton className="h-64 rounded-2xl" />
            </div>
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
        <Header>
          <div className="h-full flex items-center justify-between px-4 w-full">
            <Button variant="ghost" size="icon" asChild>
              <Link href="/">
                <ArrowLeft className="h-5 w-5" />
              </Link>
            </Button>
            <span className="font-semibold text-foreground">Wraith</span>
            <div className="w-10" />
          </div>
        </Header>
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
      <Header>
        <div className="h-full flex items-center justify-between px-4 w-full">
          <Button variant="ghost" size="icon" asChild>
            <Link href="/">
              <ArrowLeft className="h-5 w-5" />
            </Link>
          </Button>
          <span className="font-semibold text-foreground">Wraith</span>
          <Button variant="ghost" size="icon" asChild>
            <Link href={`/export/${sessionId}`}>
              <FileDown className="h-5 w-5" />
            </Link>
          </Button>
        </div>
      </Header>
      <main className="pt-[64px]" style={{ paddingTop: LAYOUT.headerHeight + 16 }}>
        <Container className="py-8 max-w-6xl mx-auto space-y-8">
          {/* Classification + Recommendation */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="space-y-4">
              <GameTypeBadge
                gameType={classification.primary_classification}
                confidence={classification.confidence}
                description={classification.reasoning}
              />
              <RecommendationCard
                recommendation={solution.recommended_strategy}
                outcome={solution.expected_outcome}
                confidence={classification.confidence}
                isVerified={metadata.verification_passed}
                equilibrium={solution.equilibrium}
              />
            </div>

            {/* Visualizations */}
            <div>
              <h2 className="text-lg font-semibold text-foreground mb-4">
                Visualization
              </h2>
              <VisualizationTabs
                data={visualization}
                equilibrium={solution.equilibrium}
              />
            </div>
          </div>

          {/* Explanation */}
          <ExplanationPanel
            reasoning={explanation.reasoning}
            tradeoffs={explanation.tradeoffs}
            assumptions={explanation.assumptions}
          />

          {/* What-if Analysis with comparison */}
          <AssumptionSliders
            key={data.analysis_id}
            parameters={interactive_params}
            onRefine={handleRefine}
            isRefining={refining}
            previousEquilibrium={previousEquilibrium}
            currentEquilibrium={solution.equilibrium}
          />
        </Container>
      </main>
    </div>
  );
}
