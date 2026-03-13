"use client";

import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { GlassCard } from "@/components/ui/glass-card";
import { getShuffledExampleCards, type ExampleScenario } from "@/lib/examples";
import { stagger, hoverLift } from "@/lib/animations";
import { cn } from "@/lib/utils";

const CARD_COUNT = 4;

interface ExampleTemplatesProps {
  onSelect: (fullScenario: string) => void;
  className?: string;
}

function ExampleCard({
  example,
  onSelect,
  index,
}: {
  example: ExampleScenario;
  onSelect: (fullScenario: string) => void;
  index: number;
}) {
  const Icon = example.icon;
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.1, duration: 0.35, ease: "easeOut" }}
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
  const [cards, setCards] = useState<ExampleScenario[]>([]);
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    // Deferred to avoid hydration mismatch (shuffle produces random output)
    setCards(getShuffledExampleCards(CARD_COUNT)); // eslint-disable-line react-hooks/set-state-in-effect
    setMounted(true);
  }, []);

  if (!mounted || cards.length === 0) {
    return (
      <motion.div
        initial="hidden"
        animate="visible"
        variants={stagger}
        className={cn("grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4", className)}
      >
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="h-32 rounded-lg bg-zinc-800/30 animate-pulse" />
        ))}
      </motion.div>
    );
  }

  return (
    <motion.div
      initial="hidden"
      animate="visible"
      variants={stagger}
      className={cn("grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4", className)}
    >
      {cards.map((example, index) => (
        <ExampleCard
          key={example.id}
          example={example}
          onSelect={onSelect}
          index={index}
        />
      ))}
    </motion.div>
  );
}
