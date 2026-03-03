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

function toExampleScenario(e: ScenarioExample): ExampleScenario {
  return {
    id: e.id,
    title: e.label,
    icon: CATEGORY_ICONS[e.category],
    description: e.label,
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
