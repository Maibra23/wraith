"use client";

import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { getShuffledExamples, type ScenarioExample } from "@/lib/scenario-examples";
import { cn } from "@/lib/utils";

const QUICK_CHIP_COUNT = 8;

interface QuickExamplesProps {
  onSelect: (scenario: string) => void;
  className?: string;
}

export function QuickExamples({ onSelect, className }: QuickExamplesProps) {
  const [shuffled, setShuffled] = useState<ScenarioExample[]>([]);
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    // Deferred to avoid hydration mismatch (shuffle produces random output)
    setShuffled(getShuffledExamples(QUICK_CHIP_COUNT)); // eslint-disable-line react-hooks/set-state-in-effect
    setMounted(true);
  }, []);

  if (!mounted || shuffled.length === 0) {
    return (
      <div className={cn("space-y-2", className)}>
        <p className="text-sm text-foreground-muted">Quick start:</p>
        <div className="flex flex-wrap gap-2 min-h-[2.25rem]" />
      </div>
    );
  }

  return (
    <div className={cn("space-y-2", className)}>
      <p className="text-sm text-foreground-muted">Quick start:</p>
      <div
        className={cn(
          "flex gap-2 overflow-x-auto pb-1",
          "snap-x snap-mandatory md:snap-none"
        )}
      >
        {shuffled.map((example, index) => (
          <motion.button
            key={example.id}
            type="button"
            onClick={() => onSelect(example.scenario)}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.05, duration: 0.25 }}
            className={cn(
              "shrink-0 snap-start rounded-md border border-input bg-transparent px-3 py-1.5 text-xs text-foreground-muted",
              "transition hover:border-line-strong hover:bg-background-elevated hover:text-foreground",
              "focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
            )}
          >
            {example.label}
          </motion.button>
        ))}
      </div>
    </div>
  );
}
