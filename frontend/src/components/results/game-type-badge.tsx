"use client";

import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { PRINT_COLORS } from "@/lib/export/print-styles";
import { Info } from "lucide-react";

interface GameTypeBadgeProps {
  gameType: string;
  confidence: number;
  description?: string;
  className?: string;
  /** When true, use print-optimized (white background) styling. */
  printMode?: boolean;
}

/** Map technical classification IDs to clear, user-facing labels. Avoids jargon like "Cheap Talk". */
const GAME_TYPE_DISPLAY_NAMES: Record<string, string> = {
  cheap_talk: "Costless Communication",
  beer_quiche: "Beer-Quiche Game",
  job_market_signaling: "Job Market Signaling",
  prisoners_dilemma: "Prisoner's Dilemma",
  coordination: "Pure Coordination",
  harmony: "Harmony",
  battle_of_sexes: "Battle of the Sexes",
  stag_hunt: "Stag Hunt",
  chicken: "Chicken",
  matching_pennies: "Outguessing Game",
  deadlock: "Deadlock",
  nash_bargaining: "Nash Bargaining",
  ultimatum_game: "Ultimatum Game",
  alternating_offers: "Alternating Offers",
  divide_dollar: "Divide the Dollar",
  stackelberg: "Sequential (Leader–Follower)",
  centipede: "Centipede",
  trust_game: "Trust Game",
  entry_deterrence: "Entry Deterrence",
  public_goods: "Public Goods",
  tragedy_of_commons: "Tragedy of the Commons",
  volunteer_dilemma: "Volunteer's Dilemma",
  minority_game: "Minority Game",
  first_price_auction: "First-Price Auction",
  second_price_auction: "Second-Price Auction",
};

export function formatGameType(value: string): string {
  const key = value.toLowerCase().replace(/\s+/g, "_");
  return GAME_TYPE_DISPLAY_NAMES[key] ?? value
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1).toLowerCase())
    .join(" ");
}

type ConfidenceBand = "high" | "moderate" | "low";

function getConfidenceBand(confidence: number): ConfidenceBand {
  const pct = confidence * 100;
  if (pct >= 80) return "high";
  if (pct >= 60) return "moderate";
  return "low";
}

const BAND_LABELS: Record<ConfidenceBand, string> = {
  high: "High match",
  moderate: "Moderate match",
  low: "Uncertain match",
};

const BAND_COLORS: Record<ConfidenceBand, string> = {
  high: "text-success",
  moderate: "text-warning",
  low: "text-destructive",
};

const BAND_COLORS_PRINT: Record<ConfidenceBand, string> = {
  high: PRINT_COLORS.accent.success,
  moderate: PRINT_COLORS.accent.warning,
  low: "#dc2626",
};

const BAND_EXPLANATIONS: Record<ConfidenceBand, string> = {
  high: "Your scenario clearly matches this type of strategic situation. The analysis is well-suited to your description.",
  moderate: "Your scenario fits this category, though some details could suggest other interpretations as well.",
  low: "Your scenario could fit several different categories. The recommendation reflects one reasonable interpretation.",
};

export function GameTypeBadge({
  gameType,
  confidence,
  description,
  className,
  printMode = false,
}: GameTypeBadgeProps) {
  const label = formatGameType(gameType);
  const confidencePct = Math.round(confidence * 100);
  const band = getConfidenceBand(confidence);
  const reasoningText = description ?? `Classified as ${label}.`;

  const containerStyle = printMode
    ? { backgroundColor: "#f3f4f6", borderColor: PRINT_COLORS.border, color: PRINT_COLORS.text.primary }
    : undefined;
  const bandStyle = printMode ? { color: BAND_COLORS_PRINT[band] } : undefined;
  const containerClass = cn(
    "inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 cursor-help",
    !printMode && "focus-ring border-line bg-background-elevated",
    className
  );
  const content = (
    <>
      {printMode ? (
        <Badge
          variant="secondary"
          className="font-medium"
          style={{ backgroundColor: "#e5e7eb", color: PRINT_COLORS.text.primary }}
        >
          {label}
        </Badge>
      ) : (
        <span className="text-xs font-medium text-foreground">{label}</span>
      )}
      <span className={cn("text-xs font-medium", !printMode && BAND_COLORS[band])} style={bandStyle}>
        {BAND_LABELS[band]}
      </span>
      <Info
        className={cn("h-3.5 w-3.5", !printMode && "text-foreground-muted")}
        style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}
        aria-hidden
      />
    </>
  );

  return (
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger asChild>
          {printMode ? (
            <div className={containerClass} style={containerStyle}>
              {content}
            </div>
          ) : (
            <button type="button" className={containerClass}>
              {content}
            </button>
          )}
        </TooltipTrigger>
        <TooltipContent side="bottom" className="max-w-sm space-y-2 p-3">
          <p className="text-xs text-foreground">{reasoningText}</p>
          <div className="border-t border-line pt-2">
            <p className="text-xs">
              <span className={cn("font-medium", BAND_COLORS[band])}>
                Classification confidence: {confidencePct}%
              </span>
            </p>
            <p className="text-xs text-foreground-muted mt-1">
              {BAND_EXPLANATIONS[band]}
            </p>
          </div>
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
}
