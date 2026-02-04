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

export function GameTypeBadge({
  gameType,
  confidence,
  description,
  className,
}: GameTypeBadgeProps) {
  const label = formatGameType(gameType);
  const confidencePct = Math.round(confidence * 100);
  const tooltipContent = description ?? `Classified as ${label} with ${confidencePct}% confidence.`;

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
            <span className="text-sm text-foreground-muted">{confidencePct}%</span>
            <Info className="h-3.5 w-3.5 text-foreground-muted" />
          </div>
        </TooltipTrigger>
        <TooltipContent side="bottom" className="max-w-xs">
          <p className="text-xs">{tooltipContent}</p>
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
}
