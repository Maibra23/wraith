"use client";

import { useState, useEffect } from "react";
import { getShuffledExampleCards, type ExampleScenario } from "@/lib/examples";
import { cn } from "@/lib/utils";

const CARD_COUNT = 4;
const GRID = "grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4";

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
    <button
      type="button"
      onClick={() => onSelect(example.fullScenario)}
      className={cn(
        "focus-ring h-full p-4 flex flex-col gap-3 text-left rounded-2xl transition-colors",
        "bg-background-card border border-line hover:border-line-strong hover:bg-background-elevated"
      )}
    >
      <span className="flex items-center gap-3">
        <Icon className="w-5 h-5 shrink-0 text-foreground-muted" aria-hidden />
        <span className="font-semibold text-foreground">{example.title}</span>
      </span>
      <span className="text-sm text-foreground-muted line-clamp-2">{example.description}</span>
    </button>
  );
}

export function ExampleTemplates({ onSelect, className }: ExampleTemplatesProps) {
  const [cards, setCards] = useState<ExampleScenario[]>([]);

  useEffect(() => {
    // Deferred to avoid hydration mismatch (shuffle produces random output)
    setCards(getShuffledExampleCards(CARD_COUNT)); // eslint-disable-line react-hooks/set-state-in-effect
  }, []);

  if (cards.length === 0) {
    return (
      <div className={cn(GRID, className)}>
        {[1, 2, 3, 4].map((i) => (
          <div
            key={i}
            className="h-32 rounded-2xl bg-background-card border border-line motion-safe:animate-pulse"
          />
        ))}
      </div>
    );
  }

  return (
    <div className={cn(GRID, className)}>
      {cards.map((example) => (
        <ExampleCard key={example.id} example={example} onSelect={onSelect} />
      ))}
    </div>
  );
}
