"use client";

import { motion } from "framer-motion";
import { GlassCard } from "@/components/ui/glass-card";
import { EXAMPLE_SCENARIOS, type ExampleScenario } from "@/lib/examples";
import { scale, stagger, hoverLift } from "@/lib/animations";
import { cn } from "@/lib/utils";

interface ExampleTemplatesProps {
  onSelect: (fullScenario: string) => void;
  className?: string;
}

function ExampleCard({
  example,
  onSelect,
}: {
  example: ExampleScenario;
  onSelect: (fullScenario: string) => void;
}) {
  const Icon = example.icon;
  return (
    <motion.div
      initial="hidden"
      animate="visible"
      variants={scale}
      {...hoverLift}
      className="cursor-pointer"
      onClick={() => onSelect(example.fullScenario)}
    >
      <GlassCard
        className={cn(
          "p-4 h-full transition hover:border-zinc-600/50 hover:bg-zinc-800/60",
          "flex flex-col gap-3"
        )}
      >
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-lg bg-primary/10 text-primary">
            <Icon className="w-5 h-5" />
          </div>
          <h3 className="font-semibold text-foreground">{example.title}</h3>
        </div>
        <p className="text-sm text-foreground-muted line-clamp-2">
          {example.description}
        </p>
      </GlassCard>
    </motion.div>
  );
}

export function ExampleTemplates({ onSelect, className }: ExampleTemplatesProps) {
  return (
    <motion.div
      initial="hidden"
      animate="visible"
      variants={stagger}
      className={cn("grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4", className)}
    >
      {EXAMPLE_SCENARIOS.map((example) => (
        <ExampleCard
          key={example.id}
          example={example}
          onSelect={onSelect}
        />
      ))}
    </motion.div>
  );
}
