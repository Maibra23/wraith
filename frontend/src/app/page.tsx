"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Container } from "@/components/layout/container";
import { HeroSection } from "@/components/input/hero-section";
import { ScenarioInput } from "@/components/input/scenario-input";
import { QuickExamples } from "@/components/input/quick-examples";
import { ExampleTemplates } from "@/components/input/example-templates";
import { AnalysisProgress } from "@/components/input/analysis-progress";
import { Button } from "@/components/ui/button";
import { toast } from "@/hooks/use-toast";
import { analyzeScenario, ApiError } from "@/lib/api";
import { motion } from "framer-motion";
import { fadeIn, slideUp } from "@/lib/animations";

const MIN_SCENARIO_LENGTH = 10;

export default function InputPage() {
  const router = useRouter();
  const [scenario, setScenario] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [analyzeStartTime, setAnalyzeStartTime] = useState<number | null>(null);

  const handleSubmit = async () => {
    const trimmed = scenario.trim();
    if (trimmed.length < MIN_SCENARIO_LENGTH || isLoading) return;

    setIsLoading(true);
    setAnalyzeStartTime(Date.now());
    try {
      const data = await analyzeScenario(trimmed);
      if (data.analysis_id) {
        router.push(`/results/${data.analysis_id}`);
      } else {
        throw new Error("No session ID in response");
      }
    } catch (e) {
      const raw = e instanceof ApiError ? e.message : e instanceof Error ? e.message : "";
      const retryable = e instanceof ApiError ? e.retryable : false;
      const title = retryable ? "Temporary issue" : "Analysis could not complete";
      const description = raw || "Something went wrong. Try rephrasing your scenario or using one of the examples below.";
      setIsLoading(false);
      setAnalyzeStartTime(null);
      toast({
        variant: "destructive",
        title,
        description,
      });
    }
  };

  const handleExampleSelect = (fullScenario: string) => {
    setScenario(fullScenario);
  };

  return (
    <div className="min-h-screen bg-background">
      <main className="pt-12">
        <Container className="py-12 max-w-4xl mx-auto">
          {isLoading && analyzeStartTime ? (
            <AnalysisProgress startTime={analyzeStartTime} />
          ) : (
            <motion.div
              initial="hidden"
              animate="visible"
              variants={fadeIn}
            >
              {/* Split layout: value prop left, input right */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-12 items-start">
                {/* Left: value proposition */}
                <motion.div variants={slideUp} className="space-y-6 lg:sticky lg:top-24">
                  <HeroSection />
                  <ul className="space-y-3 text-foreground-muted">
                    <li className="flex items-start gap-3">
                      <span className="mt-1 h-2 w-2 rounded-full bg-primary shrink-0" />
                      <span className="text-sm">Describe any competitive scenario in plain language and get optimal strategies backed by game theory</span>
                    </li>
                    <li className="flex items-start gap-3">
                      <span className="mt-1 h-2 w-2 rounded-full bg-success shrink-0" />
                      <span className="text-sm">Visualize payoff matrices, game trees, Pareto frontiers, and more</span>
                    </li>
                    <li className="flex items-start gap-3">
                      <span className="mt-1 h-2 w-2 rounded-full bg-warning shrink-0" />
                      <span className="text-sm">Adjust assumptions with interactive sliders and see how outcomes shift in real time</span>
                    </li>
                  </ul>
                </motion.div>

                {/* Right: input area */}
                <motion.div variants={slideUp} className="space-y-6">
                  <ScenarioInput
                    value={scenario}
                    onChange={setScenario}
                    onSubmit={handleSubmit}
                    disabled={isLoading}
                  />
                  <QuickExamples onSelect={handleExampleSelect} />
                  <div className="flex flex-col items-center gap-3">
                    <Button
                      onClick={handleSubmit}
                      disabled={scenario.trim().length < MIN_SCENARIO_LENGTH || isLoading}
                      size="lg"
                      className="w-full"
                    >
                      Analyze scenario
                    </Button>
                    <span className="text-sm text-foreground-muted">
                      At least {MIN_SCENARIO_LENGTH} characters
                    </span>
                  </div>
                </motion.div>
              </div>

              {/* Examples: horizontal scrollable strip */}
              <div className="mt-16">
                <h2 className="text-lg font-semibold text-foreground mb-4">
                  Try an example
                </h2>
                <ExampleTemplates onSelect={handleExampleSelect} />
              </div>
            </motion.div>
          )}
        </Container>
      </main>
    </div>
  );
}
