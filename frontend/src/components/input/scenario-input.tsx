"use client";

import * as React from "react";
import { Textarea } from "@/components/ui/textarea";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import { Info, AlertCircle, CheckCircle2, Lightbulb } from "lucide-react";

interface ScenarioInputProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  disabled?: boolean;
  placeholder?: string;
  className?: string;
  showComplexityMeter?: boolean;
}

// A realistic first-person example that shows the one essential ingredient: a value per outcome
const DEFAULT_PLACEHOLDER =
  "Example: My roommate and I keep leaving the dishes. Each of us can clean now or wait for the other. " +
  "If we both clean, we each rate it 6/10. If only one of us cleans, the cleaner gets 4 and the other gets 8. " +
  "If neither cleans, we both get 0. Should I clean or wait?";

// Validation thresholds
const MIN_LENGTH = 10;
const SHORT_LENGTH = 100;
const IDEAL_LENGTH = 200;
const MAX_LENGTH = 3000;

// Check if scenario contains numeric values
function hasNumbers(text: string): boolean {
  return /\d+/.test(text);
}

// Detect scenario elements for complexity meter
function detectElements(text: string): {
  playersDetected: boolean;
  actionsDetected: boolean;
  payoffsDetected: boolean;
  timingDetected: boolean;
} {
  const lower = text.toLowerCase();

  // Players: look for player-like patterns
  const playersDetected = /\b(player|firm|company|bidder|party|alice|bob|buyer|seller|you|opponent|i |we )\b/i.test(text) ||
    /\b(and|vs\.?|versus)\b/i.test(text);

  // Actions: look for action-related words
  const actionsDetected = /\b(choose|decide|decides|whether|either|can|could|option|strategy|action|cooperate|defect|accept|reject|bid|offer|enter|stay|high|low|pay|go|wait|join|split|should)\b/i.test(text);

  // Payoffs: look for numeric values with context
  const payoffsDetected = /\$?\d+(\.\d+)?(%|k|m|points?|years?|dollars?)?/i.test(text) ||
    /\b(earns?|gets?|receives?|wins?|loses?|payoff|profit|cost|value)\b.*\d/i.test(text);

  // Timing: look for timing indicators
  const timingDetected = /\b(simultaneous|sequen|first|then|after|before|observ|repeated|round|turn)\b/i.test(text);

  return { playersDetected, actionsDetected, payoffsDetected, timingDetected };
}

// Get validation feedback based on input state
function getValidationFeedback(value: string): {
  type: "empty" | "too-short" | "short" | "no-numbers" | "long" | "good";
  message: string;
  icon: React.ReactNode;
  color: string;
} {
  const len = value.trim().length;

  if (len === 0) {
    return {
      type: "empty",
      message: "Start with: Who are the players? What can they do? What is each outcome worth?",
      icon: <Lightbulb className="h-3.5 w-3.5" />,
      color: "text-foreground-muted",
    };
  }

  if (len < MIN_LENGTH) {
    return {
      type: "too-short",
      message: `Add ${MIN_LENGTH - len} more characters to analyze`,
      icon: <AlertCircle className="h-3.5 w-3.5" />,
      color: "text-warning",
    };
  }

  if (len < SHORT_LENGTH) {
    return {
      type: "short",
      message: "Add what each outcome is worth to each side (money, points or a 0-10 rating)",
      icon: <Info className="h-3.5 w-3.5" />,
      color: "text-foreground-muted",
    };
  }

  if (!hasNumbers(value)) {
    return {
      type: "no-numbers",
      message: "Add numbers: the answer is computed from what each outcome is worth (rough 0-10 ratings are fine)",
      icon: <AlertCircle className="h-3.5 w-3.5" />,
      color: "text-warning",
    };
  }

  if (len > MAX_LENGTH) {
    return {
      type: "long",
      message: "Consider simplifying. Very long scenarios may process slowly.",
      icon: <AlertCircle className="h-3.5 w-3.5" />,
      color: "text-warning",
    };
  }

  if (len >= IDEAL_LENGTH) {
    return {
      type: "good",
      message: "Looks complete. Ready to analyze.",
      icon: <CheckCircle2 className="h-3.5 w-3.5" />,
      color: "text-success",
    };
  }

  return {
    type: "good",
    message: "",
    icon: null,
    color: "",
  };
}

export function ScenarioInput({
  value,
  onChange,
  onSubmit,
  disabled = false,
  placeholder = DEFAULT_PLACEHOLDER,
  className,
  showComplexityMeter: showComplexityMeterProp = false,
}: ScenarioInputProps) {
  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
      e.preventDefault();
      onSubmit();
    }
  };

  const feedback = getValidationFeedback(value);
  const elements = detectElements(value);
  // Show complexity meter from first character for early guidance
  const showComplexityMeterUI = showComplexityMeterProp && value.trim().length >= 1;

  return (
    <div className={cn("space-y-2", className)}>
      <TooltipProvider delayDuration={500}>
        <Tooltip>
          <TooltipTrigger asChild>
            <Textarea
              aria-label="Describe your situation"
              aria-describedby="scenario-privacy-note"
              value={value}
              onChange={(e) => onChange(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={placeholder}
              disabled={disabled}
              rows={5}
              minLength={MIN_LENGTH}
              className={cn(
                "min-h-[140px] resize-y bg-background-card text-base transition-colors",
                feedback.type === "good" && "border-success/30 focus:border-success/50"
              )}
            />
          </TooltipTrigger>
          <TooltipContent side="top" className="max-w-sm">
            <p className="text-xs">
              {feedback.message || "Describe who is involved, what they can do, and the payoffs."}
            </p>
          </TooltipContent>
        </Tooltip>
      </TooltipProvider>
      <p id="scenario-privacy-note" className="text-xs text-foreground-muted">
        Your text is sent to an outside AI language model. Please leave out names and other personal details.
      </p>
      <div className="flex justify-between items-start gap-4">
        <div className="flex items-center gap-2 min-h-[20px]">
          {feedback.message && (
            <>
              <span className={cn("shrink-0", feedback.color)}>{feedback.icon}</span>
              <span className={cn("text-xs", feedback.color)}>{feedback.message}</span>
            </>
          )}
        </div>
        <div className="flex items-center gap-3 text-xs text-foreground-muted shrink-0">
          <span className="tabular-nums">{value.length} chars</span>
          <span className="hidden sm:inline">Ctrl+Enter to submit</span>
        </div>
      </div>

      {/* Complexity meter - shows detected elements (opt-in) */}
      {showComplexityMeterUI && (
        <div className="flex flex-wrap gap-2 pt-1">
          <span className={cn(
            "inline-flex items-center gap-1 text-xs px-1.5 py-0.5 rounded border",
            elements.playersDetected
              ? "text-success border-success/30 bg-success/5"
              : "text-foreground-muted border-line"
          )}>
            {elements.playersDetected ? "✓" : "○"} Players
          </span>
          <span className={cn(
            "inline-flex items-center gap-1 text-xs px-1.5 py-0.5 rounded border",
            elements.actionsDetected
              ? "text-success border-success/30 bg-success/5"
              : "text-foreground-muted border-line"
          )}>
            {elements.actionsDetected ? "✓" : "○"} Actions
          </span>
          <span className={cn(
            "inline-flex items-center gap-1 text-xs px-1.5 py-0.5 rounded border",
            elements.payoffsDetected
              ? "text-success border-success/30 bg-success/5"
              : "text-foreground-muted border-line"
          )}>
            {elements.payoffsDetected ? "✓" : "○"} Payoffs
          </span>
          <span className={cn(
            "inline-flex items-center gap-1 text-xs px-1.5 py-0.5 rounded border",
            elements.timingDetected
              ? "text-success border-success/30 bg-success/5"
              : "text-foreground-muted border-line"
          )}>
            {elements.timingDetected ? "✓" : "○"} Timing (optional)
          </span>
          {elements.playersDetected && elements.actionsDetected && elements.payoffsDetected && (
            <span className="text-xs text-success ml-1">All found</span>
          )}
        </div>
      )}
    </div>
  );
}
