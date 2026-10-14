"use client";

import * as React from "react";
import { motion } from "framer-motion";
import { Button } from "@/components/ui/button";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import { AlertTriangle, CheckCircle2, X, Edit3, ArrowRight } from "lucide-react";

interface ValidationResult {
  playersDetected: boolean;
  actionsDetected: boolean;
  payoffsDetected: boolean;
  timingDetected: boolean;
  hasNumbers: boolean;
  length: number;
}

interface ValidationDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  validation: ValidationResult;
  onContinue: () => void;
  onEdit: () => void;
}

const VALIDATION_ITEMS = [
  {
    key: "payoffsDetected" as const,
    label: "What each outcome is worth",
    description: "Numbers the answer is computed from",
    suggestion: "Give money, points or a 0-10 rating for each outcome, e.g. 'If we both clean, we each rate it 6; if only I clean, I get 4 and they get 8.'",
  },
  {
    key: "playersDetected" as const,
    label: "Who is deciding",
    description: "The people or organisations involved",
    suggestion: "Name the sides, e.g. 'my roommate and I' or 'our firm and a competitor'",
  },
  {
    key: "actionsDetected" as const,
    label: "The choices",
    description: "What each side can do",
    suggestion: "Say what each side can choose, e.g. 'clean now or wait'",
  },
];

export function ValidationDialog({
  open,
  onOpenChange,
  validation,
  onContinue,
  onEdit,
}: ValidationDialogProps) {
  if (!open) return null;

  const passedCount = VALIDATION_ITEMS.filter((item) => validation[item.key]).length;
  const allPassed = passedCount === VALIDATION_ITEMS.length;
  const hasWarnings = passedCount < VALIDATION_ITEMS.length;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="absolute inset-0 bg-background/80 backdrop-blur-sm" onClick={() => onOpenChange(false)} />
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0, scale: 0.95 }}
        className="relative w-full max-w-md mx-4"
      >
        <GlassCard className="p-6 space-y-5">
          {/* Header */}
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertTriangle className={cn(
                "h-5 w-5",
                allPassed ? "text-emerald-400" : "text-amber-400"
              )} />
              <h2 className="text-lg font-semibold text-foreground">
                Add what each outcome is worth
              </h2>
            </div>
            <button
              onClick={() => onOpenChange(false)}
              className="p-1 rounded-md hover:bg-zinc-800 transition-colors"
            >
              <X className="h-4 w-4 text-foreground-muted" />
            </button>
          </div>

          {/* Validation items */}
          <div className="space-y-2">
            {VALIDATION_ITEMS.map((item) => {
              const passed = validation[item.key];
              return (
                <div
                  key={item.key}
                  className={cn(
                    "flex items-start gap-3 p-3 rounded-lg border",
                    passed
                      ? "border-emerald-500/30 bg-emerald-500/5"
                      : "border-amber-500/30 bg-amber-500/5"
                  )}
                >
                  {passed ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
                  ) : (
                    <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
                  )}
                  <div className="flex-1 min-w-0">
                    <p className={cn(
                      "text-sm font-medium",
                      passed ? "text-emerald-400" : "text-amber-400"
                    )}>
                      {passed ? item.label : `${item.label}: missing`}
                    </p>
                    {!passed && (
                      <p className="text-xs text-foreground-muted mt-0.5">
                        {item.suggestion}
                      </p>
                    )}
                  </div>
                </div>
              );
            })}
          </div>

          {/* Summary */}
          <div className="text-sm text-foreground-muted">
            {allPassed ? (
              <p className="text-emerald-400">
                Your scenario looks complete. Ready to analyze!
              </p>
            ) : (
              <p>
                The answer is computed from numbers, so a scenario without any usually comes back
                asking for them. Rough values are fine: a 0-10 rating per outcome works.
                {hasWarnings && passedCount < VALIDATION_ITEMS.length - 1 && " Naming the sides and their choices helps too."}
              </p>
            )}
          </div>

          {/* Length indicator */}
          <div className="flex items-center justify-between text-xs text-foreground-muted border-t border-zinc-800/50 pt-3">
            <span>Scenario length: {validation.length} characters</span>
            <span className={cn(
              validation.length >= 200 ? "text-emerald-400" :
              validation.length >= 100 ? "text-foreground-muted" :
              "text-amber-400"
            )}>
              {validation.length >= 200 ? "Good" :
               validation.length >= 100 ? "Minimal" :
               "Very short"}
            </span>
          </div>

          {/* Actions */}
          <div className="flex items-center justify-end gap-3 pt-2">
            <Button
              variant="outline"
              onClick={() => {
                onEdit();
                onOpenChange(false);
              }}
              className="gap-1.5"
            >
              <Edit3 className="h-3.5 w-3.5" />
              Edit scenario
            </Button>
            <Button
              onClick={() => {
                onContinue();
                onOpenChange(false);
              }}
              className="gap-1.5"
            >
              Continue anyway
              <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </div>
        </GlassCard>
      </motion.div>
    </div>
  );
}

// Helper to generate validation result
export function validateScenario(text: string): ValidationResult {
  const lower = text.toLowerCase();

  const playersDetected = /\b(player|firm|company|bidder|party|alice|bob|buyer|seller|you|opponent|i |we )\b/i.test(text) ||
    /\b(and|vs\.?|versus)\b/i.test(text);

  const actionsDetected = /\b(choose|decide|decides|whether|either|can|could|option|strategy|action|cooperate|defect|accept|reject|bid|offer|enter|stay|high|low|pay|go|wait|join|split|should)\b/i.test(text);

  const payoffsDetected = /\$?\d+(\.\d+)?(%|k|m|points?|years?|dollars?)?/i.test(text) ||
    /\b(earns?|gets?|receives?|wins?|loses?|payoff|profit|cost|value)\b.*\d/i.test(text);

  const timingDetected = /\b(simultaneous|sequen|first|then|after|before|observ|repeated|round|turn)\b/i.test(text);

  const hasNumbers = /\d+/.test(text);

  return {
    playersDetected,
    actionsDetected,
    payoffsDetected,
    timingDetected,
    hasNumbers,
    length: text.trim().length,
  };
}
