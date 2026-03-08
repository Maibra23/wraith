"use client";

import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

// Game theory glossary definitions
const GLOSSARY: Record<string, { term: string; definition: string; example?: string }> = {
  batna: {
    term: "BATNA",
    definition: "Best Alternative to Negotiated Agreement. What you get if no deal is reached.",
    example: "Your current job offer of $80K is your BATNA when negotiating salary.",
  },
  payoff: {
    term: "Payoff",
    definition: "The outcome or value a player receives from a particular combination of actions.",
    example: "If both cooperate, each player's payoff is $50.",
  },
  equilibrium: {
    term: "Equilibrium",
    definition: "A stable outcome where no player can benefit by changing their strategy alone.",
    example: "In Prisoner's Dilemma, both defecting is an equilibrium.",
  },
  "nash equilibrium": {
    term: "Nash Equilibrium",
    definition: "A set of strategies where no player has an incentive to unilaterally deviate.",
  },
  strategy: {
    term: "Strategy",
    definition: "A complete plan of action a player will take in every possible situation.",
    example: "Always cooperate, or tit-for-tat (copy opponent's last move).",
  },
  "dominant strategy": {
    term: "Dominant Strategy",
    definition: "A strategy that is best regardless of what others do.",
    example: "In Prisoner's Dilemma, defecting is dominant (better no matter what the other does).",
  },
  "zero-sum": {
    term: "Zero-Sum",
    definition: "A situation where one player's gain equals another's loss. Total payoffs sum to zero.",
    example: "Poker is zero-sum: winnings equal losses.",
  },
  cooperation: {
    term: "Cooperation",
    definition: "When players work together for mutual benefit, often sacrificing short-term gains.",
  },
  defection: {
    term: "Defection",
    definition: "Choosing self-interest over cooperation, often for short-term personal gain.",
  },
  sequential: {
    term: "Sequential Game",
    definition: "Players take turns, with later players observing earlier moves before deciding.",
    example: "Chess is sequential: you see your opponent's move before responding.",
  },
  simultaneous: {
    term: "Simultaneous Game",
    definition: "All players choose their actions at the same time, without knowing others' choices.",
    example: "Rock-Paper-Scissors: both players reveal at once.",
  },
  "pareto optimal": {
    term: "Pareto Optimal",
    definition: "An outcome where no one can be made better off without making someone else worse off.",
  },
  coalition: {
    term: "Coalition",
    definition: "A group of players who coordinate their strategies for mutual benefit.",
    example: "Three companies forming a joint venture to share costs.",
  },
  "shapley value": {
    term: "Shapley Value",
    definition: "A fair way to divide gains among coalition members based on their contribution.",
  },
  auction: {
    term: "Auction",
    definition: "A mechanism where participants bid for items, with rules determining the winner and price.",
  },
  "first-price auction": {
    term: "First-Price Auction",
    definition: "Winner pays their own bid. Optimal strategy: bid below your true value.",
  },
  "second-price auction": {
    term: "Second-Price Auction",
    definition: "Winner pays the second-highest bid. Optimal strategy: bid your true value.",
  },
  signaling: {
    term: "Signaling",
    definition: "Actions taken to reveal private information to others.",
    example: "Getting a degree signals ability to employers.",
  },
};

interface GlossaryTermProps {
  term: string;
  children?: React.ReactNode;
  className?: string;
}

export function GlossaryTerm({ term, children, className }: GlossaryTermProps) {
  const normalizedTerm = term.toLowerCase();
  const entry = GLOSSARY[normalizedTerm];

  if (!entry) {
    return <span className={className}>{children || term}</span>;
  }

  return (
    <TooltipProvider>
      <Tooltip delayDuration={200}>
        <TooltipTrigger asChild>
          <span
            className={cn(
              "border-b border-dashed border-primary/40 cursor-help text-primary/90 hover:text-primary transition-colors",
              className
            )}
          >
            {children || entry.term}
          </span>
        </TooltipTrigger>
        <TooltipContent side="top" className="max-w-xs p-3 space-y-1.5">
          <p className="font-semibold text-foreground text-sm">{entry.term}</p>
          <p className="text-xs text-foreground-muted leading-relaxed">{entry.definition}</p>
          {entry.example && (
            <p className="text-xs text-foreground-muted/70 italic">
              e.g., {entry.example}
            </p>
          )}
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
}

// Export glossary for use in other components
export { GLOSSARY };
