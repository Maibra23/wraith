"use client";

import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { Info } from "lucide-react";

interface GameTypeBadgeProps {
  gameType: string;
  confidence: number;
  description?: string;
  className?: string;
}

function formatGameType(value: string): string {
  return value
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1).toLowerCase())
    .join(" ");
}

/** Confidence explanation for users */
const CONFIDENCE_EXPLANATION =
  "Confidence indicates how certain the system is about this game type classification. " +
  "Higher values (80%+) mean the scenario strongly matches this game type. " +
  "Lower values suggest the scenario could fit multiple game types or has ambiguous features. " +
  "The analysis and recommendation are still valid, but you may want to consider alternative interpretations.";

export function GameTypeBadge({
  gameType,
  confidence,
  description,
  className,
}: GameTypeBadgeProps) {
  const label = formatGameType(gameType);
  const confidencePct = Math.round(confidence * 100);
  const confidenceLevel =
    confidence >= 0.8 ? "high" : confidence >= 0.6 ? "medium" : "low";
  const reasoningText = description ?? `Classified as ${label}.`;
  const tooltipContent = `${reasoningText}\n\nConfidence: ${confidencePct}% (${confidenceLevel})\n\n${CONFIDENCE_EXPLANATION}`;

  return (
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger asChild>
          <div
            className={cn(
              "inline-flex items-center gap-2 rounded-lg border border-zinc-700/60 bg-zinc-800/60 px-3 py-1.5 cursor-help",
              className
            )}
          >
            <Badge variant="secondary" className="font-medium">
              {label}
            </Badge>
            <span
              className={cn(
                "text-sm",
                confidenceLevel === "high" && "text-emerald-400",
                confidenceLevel === "medium" && "text-amber-400",
                confidenceLevel === "low" && "text-rose-400"
              )}
            >
              {confidencePct}%
            </span>
            <Info className="h-3.5 w-3.5 text-foreground-muted" />
          </div>
        </TooltipTrigger>
        <TooltipContent side="bottom" className="max-w-sm whitespace-pre-line">
          <p className="text-xs">{tooltipContent}</p>
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
}
