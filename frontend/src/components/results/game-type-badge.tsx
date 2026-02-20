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
  matching_pennies: "Matching Pennies",
  deadlock: "Deadlock",
  nash_bargaining: "Nash Bargaining",
  ultimatum_game: "Ultimatum Game",
  alternating_offers: "Alternating Offers",
  divide_dollar: "Divide the Dollar",
  stackelberg: "Stackelberg",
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

function formatGameType(value: string): string {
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
  high: "text-emerald-400",
  moderate: "text-amber-400",
  low: "text-rose-400",
};

const BAND_EXPLANATIONS: Record<ConfidenceBand, string> = {
  high: "This scenario strongly matches the identified game type. The structural features and keywords are a clear fit.",
  moderate: "This scenario has features consistent with this game type, but some elements could fit other classifications.",
  low: "The classification is uncertain. The scenario may fit multiple game types — consider the recommendation as one possible interpretation.",
};

export function GameTypeBadge({
  gameType,
  confidence,
  description,
  className,
}: GameTypeBadgeProps) {
  const label = formatGameType(gameType);
  const confidencePct = Math.round(confidence * 100);
  const band = getConfidenceBand(confidence);
  const reasoningText = description ?? `Classified as ${label}.`;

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
            <span className={cn("text-xs font-medium", BAND_COLORS[band])}>
              {BAND_LABELS[band]}
            </span>
            <Info className="h-3.5 w-3.5 text-foreground-muted" />
          </div>
        </TooltipTrigger>
        <TooltipContent side="bottom" className="max-w-sm space-y-2 p-3">
          <p className="text-xs text-foreground">{reasoningText}</p>
          <div className="border-t border-zinc-700/50 pt-2">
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
