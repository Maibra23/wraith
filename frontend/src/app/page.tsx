"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Header } from "@/components/layout/header";
import { Container } from "@/components/layout/container";
import { HeroSection } from "@/components/input/hero-section";
import { ScenarioInput } from "@/components/input/scenario-input";
import { ExampleTemplates } from "@/components/input/example-templates";
import { Button } from "@/components/ui/button";
import { toast } from "@/hooks/use-toast";
import { analyzeScenario } from "@/lib/api";

const MIN_SCENARIO_LENGTH = 10;

export default function InputPage() {
  const router = useRouter();
  const [scenario, setScenario] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async () => {
    const trimmed = scenario.trim();
    if (trimmed.length < MIN_SCENARIO_LENGTH || isLoading) return;

    setIsLoading(true);
    try {
      const res = await analyzeScenario(trimmed);
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail || "Analysis failed");
      }
      const data = await res.json();
      const sessionId = data.analysis_id;
      if (sessionId) {
        router.push(`/results/${sessionId}`);
      } else {
        throw new Error("No session ID in response");
      }
    } catch (e) {
      const message = e instanceof Error ? e.message : "Analysis failed. Please try again.";
      setIsLoading(false);
      toast({
        variant: "destructive",
        title: "Analysis failed",
        description: message,
      });
    }
  };

  const handleExampleSelect = (fullScenario: string) => {
    setScenario(fullScenario);
  };

  return (
    <div className="min-h-screen bg-background">
      <Header />
      <main className="pt-[64px]">
        <Container className="py-12 max-w-3xl mx-auto">
          <HeroSection />
          <div className="space-y-6">
            <ScenarioInput
              value={scenario}
              onChange={setScenario}
              onSubmit={handleSubmit}
              disabled={isLoading}
            />
            <div className="flex flex-col items-center gap-3">
              <Button
                onClick={handleSubmit}
                disabled={scenario.trim().length < MIN_SCENARIO_LENGTH || isLoading}
                size="lg"
                className="w-full sm:w-auto"
              >
                {isLoading ? "Analyzing…" : "Analyze"}
              </Button>
              <span className="text-sm text-foreground-muted">
                At least {MIN_SCENARIO_LENGTH} characters
              </span>
            </div>
          </div>
          <div className="mt-12">
            <h2 className="text-lg font-semibold text-foreground mb-4">
              Example scenarios
            </h2>
            <ExampleTemplates onSelect={handleExampleSelect} />
          </div>
        </Container>
      </main>
    </div>
  );
}
