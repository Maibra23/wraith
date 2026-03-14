"use client";

import { useState, useEffect } from "react";
import { motion, AnimatePresence, useReducedMotion } from "framer-motion";
import { cn } from "@/lib/utils";
import {
  FileSearch,
  Tags,
  Calculator,
  ShieldCheck,
  MessageSquareText,
} from "lucide-react";
import { WraithLogo } from "@/components/input/hero-section";

const CANCEL_SHOW_AFTER_MS = 120_000; // 2 minutes

interface AnalysisProgressProps {
  startTime: number;
  onCancel?: () => void;
}

const PIPELINE_STAGES = [
  {
    id: "parsing",
    label: "Parsing scenario",
    description: "Extracting players, actions, payoffs, and game structure",
    icon: FileSearch,
    startAt: 0,
  },
  {
    id: "classifying",
    label: "Classifying game type",
    description: "Identifying the best-fit game theory model",
    icon: Tags,
    startAt: 5,
  },
  {
    id: "solving",
    label: "Computing equilibrium",
    description: "Running deterministic solvers for optimal strategies",
    icon: Calculator,
    startAt: 15,
  },
  {
    id: "verifying",
    label: "Verifying solution",
    description: "Checking mathematical correctness of the equilibrium",
    icon: ShieldCheck,
    startAt: 30,
  },
  {
    id: "explaining",
    label: "Generating explanation",
    description: "Building a clear narrative with tradeoffs and assumptions",
    icon: MessageSquareText,
    startAt: 50,
  },
] as const;

function getActiveStageIndex(elapsedSeconds: number): number {
  for (let i = PIPELINE_STAGES.length - 1; i >= 0; i--) {
    if (elapsedSeconds >= PIPELINE_STAGES[i].startAt) return i;
  }
  return 0;
}

export function AnalysisProgress({ startTime, onCancel }: AnalysisProgressProps) {
  const [elapsed, setElapsed] = useState(0);
  const [showCancel, setShowCancel] = useState(false);
  const reducedMotion = useReducedMotion();

  useEffect(() => {
    const interval = setInterval(() => {
      setElapsed(Math.floor((Date.now() - startTime) / 1000));
    }, 500);
    return () => clearInterval(interval);
  }, [startTime]);

  useEffect(() => {
    const timer = setTimeout(() => setShowCancel(true), CANCEL_SHOW_AFTER_MS);
    return () => clearTimeout(timer);
  }, []);

  const activeIndex = getActiveStageIndex(elapsed);

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="flex flex-col items-center py-16 space-y-10"
    >
      {/* Pulsing logo - no pulse when reduced motion preferred */}
      <motion.div
        animate={
          reducedMotion
            ? { scale: 1, opacity: 1 }
            : { scale: [1, 1.08, 1], opacity: [0.7, 1, 0.7] }
        }
        transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
        className="relative"
      >
        <div className="w-16 h-16 rounded-2xl bg-primary/20 flex items-center justify-center border border-primary/30">
          <WraithLogo className="w-10 h-10 text-primary" />
        </div>
        <div className="absolute inset-0 rounded-2xl bg-primary/20 blur-xl -z-10" />
      </motion.div>

      <div className="text-center space-y-1">
        <h2 className="text-xl font-semibold text-foreground">
          Analyzing your scenario
        </h2>
        <p className="text-sm text-foreground-muted">
          {elapsed}s elapsed
        </p>
      </div>

      {/* Pipeline stages */}
      <div className="w-full max-w-md space-y-1">
        {PIPELINE_STAGES.map((stage, i) => {
          const Icon = stage.icon;
          const isActive = i === activeIndex;
          const isComplete = i < activeIndex;
          const isPending = i > activeIndex;

          return (
            <motion.div
              key={stage.id}
              initial={{ opacity: 0, x: -10 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: i * 0.1 }}
              className={cn(
                "flex items-center gap-4 rounded-xl px-4 py-3 transition-colors",
                isActive && "bg-primary/10 border border-primary/20",
                isComplete && "opacity-60",
                isPending && "opacity-30"
              )}
            >
              <div
                className={cn(
                  "flex items-center justify-center w-9 h-9 rounded-lg shrink-0",
                  isActive && "bg-primary/20 text-primary",
                  isComplete && "bg-success/20 text-success",
                  isPending && "bg-zinc-800 text-foreground-muted"
                )}
              >
                {isActive ? (
                  reducedMotion ? (
                    <Icon className="w-4 h-4" />
                  ) : (
                    <motion.div
                      animate={{ rotate: [0, 360] }}
                      transition={{ duration: 2, repeat: Infinity, ease: "linear" }}
                    >
                      <Icon className="w-4 h-4" />
                    </motion.div>
                  )
                ) : (
                  <Icon className="w-4 h-4" />
                )}
              </div>

              <div className="flex-1 min-w-0">
                <p
                  className={cn(
                    "text-sm font-medium",
                    isActive && "text-foreground",
                    isComplete && "text-foreground-muted",
                    isPending && "text-foreground-muted"
                  )}
                >
                  {stage.label}
                </p>
                <AnimatePresence>
                  {isActive && (
                    <motion.p
                      initial={{ opacity: 0, height: 0 }}
                      animate={{ opacity: 1, height: "auto" }}
                      exit={{ opacity: 0, height: 0 }}
                      className="text-xs text-foreground-muted"
                    >
                      {stage.description}
                    </motion.p>
                  )}
                </AnimatePresence>
              </div>

              {isComplete && (
                <motion.span
                  initial={{ scale: 0 }}
                  animate={{ scale: 1 }}
                  className="text-xs text-success font-medium"
                >
                  Done
                </motion.span>
              )}
            </motion.div>
          );
        })}
      </div>

      {showCancel && onCancel && (
        <button
          type="button"
          onClick={onCancel}
          className="text-sm text-muted-foreground hover:text-foreground transition-colors underline"
        >
          Taking too long? Cancel and try again
        </button>
      )}
    </motion.div>
  );
}
