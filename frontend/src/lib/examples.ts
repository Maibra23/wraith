import type { LucideIcon } from "lucide-react";
import {
  Users,
  Handshake,
  GitBranch,
  Repeat,
  UsersRound,
  MessageSquare,
  Gavel,
  Briefcase,
} from "lucide-react";
import {
  getShuffledExamples,
  SCENARIO_EXAMPLES,
  type ScenarioExample,
  type ScenarioCategory,
} from "@/lib/scenario-examples";

export interface ExampleScenario {
  id: string;
  title: string;
  icon: LucideIcon;
  description: string;
  fullScenario: string;
}

const CATEGORY_ICONS: Record<ScenarioCategory, LucideIcon> = {
  classic_2x2: Users,
  bargaining: Handshake,
  sequential: GitBranch,
  repeated: Repeat,
  multiplayer: UsersRound,
  signaling: MessageSquare,
  auction: Gavel,
  cooperative: Briefcase,
};

/** One line under each card title saying what kind of situation it is (not a repeat of the title). */
const CATEGORY_DESCRIPTIONS: Record<ScenarioCategory, string> = {
  classic_2x2: "Two sides choose at the same time",
  bargaining: "Negotiating a price or a split",
  sequential: "One side moves, the other responds",
  repeated: "The same choice, again and again",
  multiplayer: "A group choice where some may free-ride",
  signaling: "One side knows something the other doesn't",
  auction: "Bidding against others for one prize",
  cooperative: "Sharing a cost or a gain fairly",
};

function toExampleScenario(e: ScenarioExample): ExampleScenario {
  return {
    id: e.id,
    title: e.label,
    icon: CATEGORY_ICONS[e.category],
    description: CATEGORY_DESCRIPTIONS[e.category],
    fullScenario: e.scenario,
  };
}

/** Returns a random subset of example scenarios for the card grid. Call once on mount (e.g. in component state). */
export function getShuffledExampleCards(count: number): ExampleScenario[] {
  return getShuffledExamples(count).map(toExampleScenario);
}

/** Full list of all scenario cards. Use getShuffledExampleCards(4) in the UI to show 4 random cards. */
export const EXAMPLE_SCENARIOS: ExampleScenario[] = SCENARIO_EXAMPLES.map(
  toExampleScenario
);
