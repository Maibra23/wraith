import type { AnalysisResult } from "@/types/analysis";
import saved from "@/data/solved-examples.json";

export interface SolvedExample {
  id: string;
  topic: string;
  title: string;
  teaser: string;
  scenario: string;
  result: AnalysisResult;
}

/** The day the production model read the numbers from the six texts. */
export const EXAMPLES_READ_ON = "15 October 2026";

/** Written by scripts/build_solved_examples.py; a backend test compares it with the solvers. */
export const SOLVED_EXAMPLES = saved as unknown as SolvedExample[];
