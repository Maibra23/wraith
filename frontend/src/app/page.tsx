"use client";

import { useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { Container } from "@/components/layout/container";
import { HeroSection } from "@/components/input/hero-section";
import { ScenarioInput } from "@/components/input/scenario-input";
import { ExampleTemplates } from "@/components/input/example-templates";
import { AnalysisProgress } from "@/components/input/analysis-progress";
import { validateScenario } from "@/components/input/validation-dialog";
import { Button } from "@/components/ui/button";

const GuidedWizard = dynamic(
  () => import("@/components/input/guided-wizard").then((m) => ({ default: m.GuidedWizard })),
  { ssr: false }
);

const ValidationDialog = dynamic(
  () => import("@/components/input/validation-dialog").then((m) => ({ default: m.ValidationDialog })),
  { ssr: false }
);
import { toast } from "@/hooks/use-toast";
import { analyzeScenario, ApiError, isUneditedExample } from "@/lib/api";
import { motion } from "framer-motion";
import { fadeIn, slideUp } from "@/lib/animations";
import { cn } from "@/lib/utils";
import { Swords, Handshake, GitBranch, Gavel, Users, HelpCircle, Sparkles } from "lucide-react";

const MIN_SCENARIO_LENGTH = 10;

// Template selector options
const SCENARIO_TEMPLATES = [
  {
    id: "competition",
    label: "Competition",
    icon: Swords,
    description: "Two sides choosing strategies",
    scaffold: "Two competitors, [Player A] and [Player B], must each decide between [Strategy 1] and [Strategy 2]. If both choose [Strategy 1], each earns [payoff]. If both choose [Strategy 2], each earns [payoff]. If they choose differently, [describe outcomes and payoffs].",
  },
  {
    id: "negotiation",
    label: "Negotiation",
    icon: Handshake,
    description: "Splitting value or reaching agreement",
    scaffold: "[Party A] and [Party B] are negotiating over [what]. The most [Party A] would pay (or the least they'd accept) is [amount]. If they can't agree, [Party A] [what happens to them] and [Party B] [what happens to them]. How should they split it?",
  },
  {
    id: "sequential",
    label: "Sequential",
    icon: GitBranch,
    description: "One moves, then the other responds",
    scaffold: "[First mover] decides between [Option A] and [Option B]. After observing this choice, [Second mover] then decides between [Response 1] and [Response 2]. The payoffs are: [describe outcomes for each combination].",
  },
  {
    id: "auction",
    label: "Auction",
    icon: Gavel,
    description: "Bidding for something",
    scaffold: "[Number] bidders are competing in a [first-price/second-price] sealed-bid auction for [item]. Each bidder privately values the item at [range of values]. Bidders submit their bids simultaneously, and the highest bidder wins.",
  },
  {
    id: "coalition",
    label: "Coalition",
    icon: Users,
    description: "Groups forming to share costs/benefits",
    scaffold: "[Number] players can form coalitions to share costs or benefits. If all cooperate, the total value is [amount]. Individual players can achieve [amount] alone. Subgroups of [describe] can achieve [amounts]. How should the value be divided fairly?",
  },
  {
    id: "other",
    label: "Not sure",
    icon: HelpCircle,
    description: "Describe freely",
    scaffold: "",
  },
];

export default function InputPage() {
  const router = useRouter();
  const [scenario, setScenario] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const analysisRunRef = useRef(0);
  const [analyzeStartTime, setAnalyzeStartTime] = useState<number | null>(null);
  const [selectedTemplate, setSelectedTemplate] = useState<string | null>(null);
  const [wizardOpen, setWizardOpen] = useState(false);
  const [validationOpen, setValidationOpen] = useState(false);
  // Starts off, as on the server; the saved choice is read after mount. Reading
  // localStorage during the first render made the page differ from the server's HTML.
  const [beginnerMode, setBeginnerMode] = useState(false);
  useEffect(() => {
    try {
      if (localStorage.getItem("wraith:beginnerMode") === "true") setBeginnerMode(true);
    } catch {
      // storage unavailable: keep guidance off
    }
  }, []);

  const setBeginnerModePersisted = (value: boolean) => {
    setBeginnerMode(value);
    try {
      localStorage.setItem("wraith:beginnerMode", value ? "true" : "false");
    } catch {
      // ignore
    }
  };

  const runAnalysis = async () => {
    const trimmed = scenario.trim();
    if (trimmed.length < MIN_SCENARIO_LENGTH || isLoading) return;

    // Cancel bumps the counter, so a response for an abandoned run is ignored
    const runId = ++analysisRunRef.current;
    setIsLoading(true);
    setAnalyzeStartTime(Date.now());
    try {
      const data = await analyzeScenario(trimmed);
      if (runId !== analysisRunRef.current) return;
      if (data.analysis_id) {
        router.push(`/results/${data.analysis_id}`);
      } else {
        throw new Error("No session ID in response");
      }
    } catch (e) {
      if (runId !== analysisRunRef.current) return;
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

  const handleSubmit = () => {
    const trimmed = scenario.trim();
    if (trimmed.length < MIN_SCENARIO_LENGTH || isLoading) return;

    // Only numbers are essential (the answer is computed from them); everything else has
    // sensible defaults, so the dialog appears only when the text has no numbers at all.
    // The site's own examples skip it: three rank their outcomes in words, which works.
    const validation = validateScenario(trimmed);
    if (validation.hasNumbers || isUneditedExample(trimmed)) {
      runAnalysis();
    } else {
      setValidationOpen(true);
    }
  };

  const handleExampleSelect = (fullScenario: string) => {
    setScenario(fullScenario);
    setSelectedTemplate(null);
  };

  const handleTemplateSelect = (templateId: string) => {
    const template = SCENARIO_TEMPLATES.find((t) => t.id === templateId);
    if (template) {
      setSelectedTemplate(templateId);
      if (template.scaffold) {
        setScenario(template.scaffold);
      }
    }
  };

  return (
    <div className="min-h-screen bg-background">
      <main className="pt-8 sm:pt-12">
        <Container className="py-8 sm:py-12 max-w-4xl mx-auto">
          {isLoading && analyzeStartTime ? (
            <AnalysisProgress
              startTime={analyzeStartTime}
              onCancel={() => {
                analysisRunRef.current += 1;
                setIsLoading(false);
                setAnalyzeStartTime(null);
              }}
            />
          ) : (
            <motion.div
              initial={false}
              animate="visible"
              variants={fadeIn}
            >
              {/* Vertical layout: hero at top, then input, then examples (same order on all viewports) */}
              <motion.div initial={false} variants={slideUp}>
                <HeroSection />
              </motion.div>

              <div className="flex flex-col mt-6 md:mt-0">
                {/* Input section */}
                <motion.div initial={false} variants={slideUp} className="mt-6 md:mt-10 max-w-2xl mx-auto space-y-5">
                {/* Template selector - only in beginner mode */}
                {beginnerMode && (
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <p className="text-sm font-medium text-foreground">What type of situation is this?</p>
                      <button
                        type="button"
                        onClick={() => setWizardOpen(true)}
                        className="flex items-center gap-1.5 text-xs text-primary hover:text-primary/80 transition-colors"
                      >
                        <Sparkles className="h-3 w-3" />
                        Need help?
                      </button>
                    </div>
                    <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                      {SCENARIO_TEMPLATES.map((template) => {
                        const Icon = template.icon;
                        const isSelected = selectedTemplate === template.id;
                        return (
                          <button
                            key={template.id}
                            type="button"
                            onClick={() => handleTemplateSelect(template.id)}
                            className={cn(
                              "flex items-center gap-2 px-3 py-2 rounded-lg border text-left transition-colors",
                              isSelected
                                ? "border-primary/50 bg-primary/10 text-primary"
                                : "border-zinc-700/50 hover:border-zinc-600/50 hover:bg-zinc-800/30 text-foreground-muted"
                            )}
                          >
                            <Icon className="h-4 w-4 shrink-0" />
                            <div className="min-w-0">
                              <p className={cn("text-sm font-medium truncate", isSelected && "text-primary")}>
                                {template.label}
                              </p>
                            </div>
                          </button>
                        );
                      })}
                    </div>
                    {selectedTemplate && selectedTemplate !== "other" && (
                      <p className="text-xs text-foreground-muted">
                        {SCENARIO_TEMPLATES.find((t) => t.id === selectedTemplate)?.description} — fill in the brackets below
                      </p>
                    )}
                  </div>
                )}

                <ScenarioInput
                  value={scenario}
                  onChange={setScenario}
                  onSubmit={handleSubmit}
                  disabled={isLoading}
                  showComplexityMeter={beginnerMode}
                />

                <div className="flex flex-col items-center gap-2">
                  <Button
                    onClick={handleSubmit}
                    disabled={scenario.trim().length < MIN_SCENARIO_LENGTH || isLoading}
                    size="lg"
                    className="w-full"
                  >
                    Analyze scenario
                  </Button>
                  {!beginnerMode ? (
                    <button
                      type="button"
                      onClick={() => setBeginnerModePersisted(true)}
                      className="text-sm text-foreground-muted hover:text-primary transition-colors"
                    >
                      New to game theory? Let us guide you →
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setBeginnerModePersisted(false)}
                      className="text-sm text-foreground-muted hover:text-primary transition-colors"
                    >
                      I&apos;m comfortable with game theory — hide guidance
                    </button>
                  )}
                </div>
              </motion.div>

                {/* Examples: same order on all viewports, after input */}
                <div className="mt-6 md:mt-12">
                  <h2 className="text-lg font-semibold text-foreground mb-4">
                    Or start with an example
                  </h2>
                  <ExampleTemplates onSelect={handleExampleSelect} />
                </div>
              </div>
            </motion.div>
          )}
        </Container>
      </main>

      {/* Guided Wizard Modal */}
      <GuidedWizard
        open={wizardOpen}
        onOpenChange={setWizardOpen}
        onComplete={(generatedScenario) => {
          setScenario(generatedScenario);
          setSelectedTemplate(null);
        }}
      />

      {/* Validation Dialog */}
      <ValidationDialog
        open={validationOpen}
        onOpenChange={setValidationOpen}
        validation={validateScenario(scenario)}
        onContinue={runAnalysis}
        onEdit={() => {
          // Focus will return to textarea
        }}
      />
    </div>
  );
}
