"use client";

import * as React from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import { ChevronLeft, ChevronRight, X, Sparkles, Users, Zap, DollarSign, Clock } from "lucide-react";
import { possessive, verbFor } from "@/lib/player-names";

interface GuidedWizardProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onComplete: (scenario: string) => void;
}

interface WizardState {
  playerCount: number;
  player1Name: string;
  player2Name: string;
  player1Actions: string[];
  player2Actions: string[];
  timing: "simultaneous" | "sequential" | "repeated";
  payoffs: Record<string, { p1: string; p2: string }>;
}

const INITIAL_STATE: WizardState = {
  playerCount: 2,
  player1Name: "",
  player2Name: "",
  player1Actions: ["", ""],
  player2Actions: ["", ""],
  timing: "simultaneous",
  payoffs: {},
};

const TIMING_OPTIONS = [
  { value: "simultaneous", label: "At the same time", description: "Both decide without knowing the other's choice" },
  { value: "sequential", label: "One after another", description: "Second player sees first player's choice" },
  { value: "repeated", label: "Multiple rounds", description: "The same decision happens over and over" },
] as const;

function StepIndicator({ current, total }: { current: number; total: number }) {
  return (
    <div className="flex items-center gap-2">
      {Array.from({ length: total }, (_, i) => (
        <div
          key={i}
          className={cn(
            "w-2 h-2 rounded-full transition-colors",
            i < current ? "bg-primary" : i === current ? "bg-primary/50" : "bg-zinc-700"
          )}
        />
      ))}
    </div>
  );
}

export function GuidedWizard({ open, onOpenChange, onComplete }: GuidedWizardProps) {
  const [step, setStep] = React.useState(0);
  const [state, setState] = React.useState<WizardState>(INITIAL_STATE);

  const totalSteps = 5;

  const handleNext = () => {
    if (step < totalSteps - 1) {
      setStep(step + 1);
    }
  };

  const handleBack = () => {
    if (step > 0) {
      setStep(step - 1);
    }
  };

  const handleClose = () => {
    setStep(0);
    setState(INITIAL_STATE);
    onOpenChange(false);
  };

  const generateScenario = (): string => {
    const p1 = state.player1Name || "Player 1";
    const p2 = state.player2Name || "Player 2";
    const p1Actions = state.player1Actions.filter(Boolean);
    const p2Actions = state.player2Actions.filter(Boolean);

    let scenario = `${p1} and ${p2} are making a strategic decision.\n\n`;

    // Timing
    if (state.timing === "simultaneous") {
      scenario += "They decide at the same time, without knowing each other's choice.\n\n";
    } else if (state.timing === "sequential") {
      scenario += `${p1} ${verbFor(p1, "move")} first. ${p2} ${verbFor(p2, "observe")} the choice and then ${verbFor(p2, "respond")}.\n\n`;
    } else {
      scenario += "This decision is repeated over multiple rounds.\n\n";
    }

    // Actions
    if (p1Actions.length > 0) {
      scenario += `${p1} can choose: ${p1Actions.join(" or ")}.\n`;
    }
    if (p2Actions.length > 0) {
      scenario += `${p2} can choose: ${p2Actions.join(" or ")}.\n`;
    }

    // Payoffs, read from the current actions: splitting the "a1-a2" keys would break on
    // actions that contain a hyphen, and keys of renamed actions would linger
    const payoffEntries = p1Actions.flatMap((a1) =>
      p2Actions.map((a2) => ({ a1, a2, value: state.payoffs[`${a1}-${a2}`] }))
    ).filter(({ value }) => value && (value.p1 || value.p2));
    if (payoffEntries.length > 0) {
      scenario += "\nPayoffs:\n";
      payoffEntries.forEach(({ a1, a2, value }) => {
        scenario += `- If ${p1} ${verbFor(p1, "choose")} ${a1} and ${p2} ${verbFor(p2, "choose")} ${a2}: ${p1} ${verbFor(p1, "get")} ${value.p1 || "?"}, ${p2} ${verbFor(p2, "get")} ${value.p2 || "?"}.\n`;
      });
    }

    return scenario.trim();
  };

  const handleComplete = () => {
    const scenario = generateScenario();
    onComplete(scenario);
    handleClose();
  };

  if (!open) return null;

  const minNameLength = 2;
  const minActionLength = 2;
  const canProceed = () => {
    switch (step) {
      case 0:
        return (
          state.player1Name.trim().length >= minNameLength ||
          state.player2Name.trim().length >= minNameLength
        );
      case 1:
        return (
          state.player1Actions.some((a) => a.trim().length >= minActionLength) &&
          state.player2Actions.some((a) => a.trim().length >= minActionLength)
        );
      case 2: return true; // Timing always valid
      case 3: return true; // Payoffs optional
      case 4: return true; // Review
      default: return true;
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="absolute inset-0 bg-background/80 backdrop-blur-sm" onClick={handleClose} />
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0, scale: 0.95 }}
        className="relative w-full max-w-lg mx-4"
      >
        <GlassCard className="p-6 space-y-6">
          {/* Header */}
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-primary" />
              <h2 className="text-lg font-semibold text-foreground">Scenario Builder</h2>
            </div>
            <button
              onClick={handleClose}
              className="p-1 rounded-md hover:bg-zinc-800 transition-colors"
            >
              <X className="h-4 w-4 text-foreground-muted" />
            </button>
          </div>

          <StepIndicator current={step} total={totalSteps} />

          {/* Step Content */}
          <AnimatePresence mode="wait">
            <motion.div
              key={step}
              initial={{ opacity: 0, x: 20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -20 }}
              transition={{ duration: 0.2 }}
              className="min-h-[200px]"
            >
              {step === 0 && (
                <div className="space-y-4">
                  <div className="flex items-center gap-2 text-foreground-muted mb-4">
                    <Users className="h-4 w-4" />
                    <span className="text-sm font-medium">Step 1: Who are the players?</span>
                  </div>
                  <div className="space-y-3">
                    <div>
                      <label className="text-xs text-foreground-muted mb-1 block">Player 1</label>
                      <Input
                        placeholder="e.g., Alice, Company A, You"
                        value={state.player1Name}
                        onChange={(e) => setState({ ...state, player1Name: e.target.value })}
                      />
                    </div>
                    <div>
                      <label className="text-xs text-foreground-muted mb-1 block">Player 2</label>
                      <Input
                        placeholder="e.g., Bob, Company B, Competitor"
                        value={state.player2Name}
                        onChange={(e) => setState({ ...state, player2Name: e.target.value })}
                      />
                    </div>
                  </div>
                </div>
              )}

              {step === 1 && (
                <div className="space-y-4">
                  <div className="flex items-center gap-2 text-foreground-muted mb-4">
                    <Zap className="h-4 w-4" />
                    <span className="text-sm font-medium">Step 2: What can each player do?</span>
                  </div>
                  <div className="space-y-4">
                    <div>
                      <label className="text-xs text-foreground-muted mb-2 block">
                        {possessive(state.player1Name || "Player 1")} options
                      </label>
                      <div className="flex gap-2">
                        <Input
                          placeholder="Option 1 (e.g., Cooperate)"
                          value={state.player1Actions[0]}
                          onChange={(e) => {
                            const actions = [...state.player1Actions];
                            actions[0] = e.target.value;
                            setState({ ...state, player1Actions: actions });
                          }}
                        />
                        <Input
                          placeholder="Option 2 (e.g., Defect)"
                          value={state.player1Actions[1]}
                          onChange={(e) => {
                            const actions = [...state.player1Actions];
                            actions[1] = e.target.value;
                            setState({ ...state, player1Actions: actions });
                          }}
                        />
                      </div>
                    </div>
                    <div>
                      <label className="text-xs text-foreground-muted mb-2 block">
                        {possessive(state.player2Name || "Player 2")} options
                      </label>
                      <div className="flex gap-2">
                        <Input
                          placeholder="Option 1"
                          value={state.player2Actions[0]}
                          onChange={(e) => {
                            const actions = [...state.player2Actions];
                            actions[0] = e.target.value;
                            setState({ ...state, player2Actions: actions });
                          }}
                        />
                        <Input
                          placeholder="Option 2"
                          value={state.player2Actions[1]}
                          onChange={(e) => {
                            const actions = [...state.player2Actions];
                            actions[1] = e.target.value;
                            setState({ ...state, player2Actions: actions });
                          }}
                        />
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {step === 2 && (
                <div className="space-y-4">
                  <div className="flex items-center gap-2 text-foreground-muted mb-4">
                    <Clock className="h-4 w-4" />
                    <span className="text-sm font-medium">Step 3: When do they decide?</span>
                  </div>
                  <div className="space-y-2">
                    {TIMING_OPTIONS.map((option) => (
                      <label
                        key={option.value}
                        className={cn(
                          "flex items-start gap-3 p-3 rounded-lg border cursor-pointer transition-colors",
                          state.timing === option.value
                            ? "border-primary/50 bg-primary/5"
                            : "border-zinc-700/50 hover:border-zinc-600/50"
                        )}
                      >
                        <input
                          type="radio"
                          name="timing"
                          value={option.value}
                          checked={state.timing === option.value}
                          onChange={() => setState({ ...state, timing: option.value })}
                          className="mt-0.5"
                        />
                        <div>
                          <span className="text-sm font-medium text-foreground">{option.label}</span>
                          <p className="text-xs text-foreground-muted">{option.description}</p>
                        </div>
                      </label>
                    ))}
                  </div>
                </div>
              )}

              {step === 3 && (
                <div className="space-y-4">
                  <div className="flex items-center gap-2 text-foreground-muted mb-4">
                    <DollarSign className="h-4 w-4" />
                    <span className="text-sm font-medium">Step 4: What are the payoffs?</span>
                  </div>
                  <p className="text-xs text-foreground-muted mb-3">
                    For each combination, what does each player get? (Use numbers like 10, $50, -5)
                  </p>
                  <div className="space-y-3 max-h-[200px] overflow-y-auto">
                    {state.player1Actions.filter(Boolean).map((a1) =>
                      state.player2Actions.filter(Boolean).map((a2) => {
                        const key = `${a1}-${a2}`;
                        const payoff = state.payoffs[key] || { p1: "", p2: "" };
                        return (
                          <div key={key} className="flex items-center gap-2 text-sm">
                            <span className="text-foreground-muted whitespace-nowrap w-32 truncate">
                              {a1} / {a2}:
                            </span>
                            <Input
                              placeholder={`${state.player1Name || "P1"} gets`}
                              value={payoff.p1}
                              onChange={(e) => {
                                setState({
                                  ...state,
                                  payoffs: {
                                    ...state.payoffs,
                                    [key]: { ...payoff, p1: e.target.value },
                                  },
                                });
                              }}
                              className="w-24"
                            />
                            <Input
                              placeholder={`${state.player2Name || "P2"} gets`}
                              value={payoff.p2}
                              onChange={(e) => {
                                setState({
                                  ...state,
                                  payoffs: {
                                    ...state.payoffs,
                                    [key]: { ...payoff, p2: e.target.value },
                                  },
                                });
                              }}
                              className="w-24"
                            />
                          </div>
                        );
                      })
                    )}
                    {!state.player1Actions.some(Boolean) && (
                      <p className="text-xs text-foreground-muted italic">
                        Add actions in Step 2 to define payoffs.
                      </p>
                    )}
                  </div>
                </div>
              )}

              {step === 4 && (
                <div className="space-y-4">
                  <div className="flex items-center gap-2 text-foreground-muted mb-4">
                    <Sparkles className="h-4 w-4" />
                    <span className="text-sm font-medium">Step 5: Review your scenario</span>
                  </div>
                  <div className="rounded-lg border border-zinc-700/50 bg-zinc-800/30 p-4">
                    <pre className="text-sm text-foreground whitespace-pre-wrap font-sans">
                      {generateScenario()}
                    </pre>
                  </div>
                  <p className="text-xs text-foreground-muted">
                    This will be used as your scenario. You can edit it further after generating.
                  </p>
                </div>
              )}
            </motion.div>
          </AnimatePresence>

          {/* Navigation */}
          <div className="flex items-center justify-between pt-4 border-t border-zinc-800/50">
            <Button
              variant="ghost"
              onClick={handleBack}
              disabled={step === 0}
              className="gap-1"
            >
              <ChevronLeft className="h-4 w-4" />
              Back
            </Button>
            {step === totalSteps - 1 ? (
              <Button onClick={handleComplete} className="gap-1">
                Generate Scenario
                <Sparkles className="h-4 w-4" />
              </Button>
            ) : (
              <Button
                onClick={handleNext}
                disabled={!canProceed()}
                className="gap-1"
              >
                Next
                <ChevronRight className="h-4 w-4" />
              </Button>
            )}
          </div>
        </GlassCard>
      </motion.div>
    </div>
  );
}
