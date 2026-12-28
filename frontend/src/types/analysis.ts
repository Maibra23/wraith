/**
 * Frontend types aligned with backend AnalysisResponse and related models.
 */

export interface EquilibriumResult {
  strategies: Record<string, string>;
  payoffs: Record<string, number>;
  type: string;
}

export interface GameContext {
  players?: { id: string; name?: string }[];
  actions?: Record<string, string[]>;
  payoffs?: unknown[];
  timing?: string;
  information?: string;
}

export interface ClassificationResult {
  primary_classification: string;
  confidence: number;
  reasoning: string;
}

export interface SolutionResult {
  recommended_strategy: string;
  expected_outcome: string;
  success_probability: number | null;
  equilibrium: EquilibriumResult;
  /** Other stable outcomes the solver found (e.g. a different person volunteers), best first. */
  other_equilibria?: EquilibriumResult[];
  /** Why the recommended outcome is stable and which other outcomes exist, in plain words. */
  equilibrium_note?: string | null;
}

export interface ExplanationResult {
  summary: string;
  action: string;
  opponent_perspective: string;
  outcome: string;
  insights: string;
  caveats: string;
  assumptions: string[];
}

export interface InteractiveParam {
  current: number;
  min: number;
  max: number;
  step: number;
  label: string;
}

// ---------------------------------------------------------------------------
// Visualization types
// ---------------------------------------------------------------------------

export type VisualizationType =
  | "matrix"
  | "bar"
  | "game_tree"
  | "pareto_frontier"
  | "timeline"
  | "strategy_simplex"
  | "shapley_breakdown"
  | "bid_strategy"
  | "none";

export type VisualizationPriority = "primary" | "secondary" | "advanced";

/** Payoff matrix data (classic 2×2 or N×M games). */
export interface MatrixVizData {
  rows: string[];
  cols: string[];
  cells: Array<Array<{ p1?: number; p2?: number; [key: string]: number | undefined }>>;
  /** Player IDs used for ordered equilibrium matching. */
  player1_id?: string;
  player2_id?: string;
  player1_label?: string;
  player2_label?: string;
  /** For multi-player games: extra players' fixed strategies for slicing. */
  extra_players?: Array<{
    id: string;
    name: string;
    actions: string[];
    fixed_action: string;
  }>;
}

/** Bar chart data. */
export interface BarVizData {
  labels: string[];
  values: number[];
}

/** Game tree node for sequential / signaling games. */
export interface GameTreeNode {
  id: string;
  label: string;
  player?: string;
  payoffs?: Record<string, number>;
  is_terminal?: boolean;
  is_equilibrium_path?: boolean;
}

export interface GameTreeEdge {
  from: string;
  to: string;
  action: string;
  is_equilibrium_path?: boolean;
  probability?: number;
  /** For signaling games: belief after observing signal, e.g. "P(Strong|Beer) = 0.8" */
  belief_label?: string;
  /** 0–1, used for color gradient (green high, red low) */
  belief_probability?: number;
  /** The responder's best reply at this node (drawn solid even off the equilibrium path) */
  is_best_response?: boolean;
}

export interface GameTreeVizData {
  nodes: GameTreeNode[];
  edges: GameTreeEdge[];
}

/** Pareto frontier for bargaining / cooperative games. */
export interface ParetoPoint {
  x: number;
  y: number;
  label?: string;
}

export interface ParetoFrontierVizData {
  feasible_points: ParetoPoint[];
  frontier_points: ParetoPoint[];
  disagreement_point: ParetoPoint;
  solution_point: ParetoPoint;
  x_label: string;
  y_label: string;
}

/** Timeline for repeated games. */
export interface TimelineRound {
  round: number;
  [key: string]: number | string;
}

export interface TimelineVizData {
  rounds: TimelineRound[];
  players: string[];
  metric: string; // e.g. "Cumulative Payoff" or "Action"
}

/** Strategy simplex for mixed-strategy games. */
export interface PlayerMix {
  player: string;
  actions: string[];
  probabilities: number[];
}

export interface StrategySimplexVizData {
  mixes: PlayerMix[];
  expected_payoffs?: Record<string, number>;
}

/** Shapley value breakdown for cooperative / coalition games. */
export interface ShapleyPlayer {
  player: string;
  value: number;
  percentage: number;
}

export interface ShapleyVizData {
  players: ShapleyPlayer[];
  grand_coalition_value: number;
}

/** Bid strategy curve for auction games. */
export interface BidStrategyVizData {
  curve_points: Array<{ value: number; bid: number }>;
  bidder_points: Array<{ label: string; value: number; bid: number }>;
  x_label: string;
  y_label: string;
  curve_type: string;
}

/** Union of all possible viz data shapes. */
export type VizDataMap = {
  matrix: MatrixVizData;
  bar: BarVizData;
  game_tree: GameTreeVizData;
  pareto_frontier: ParetoFrontierVizData;
  timeline: TimelineVizData;
  strategy_simplex: StrategySimplexVizData;
  shapley_breakdown: ShapleyVizData;
  bid_strategy: BidStrategyVizData;
  none: Record<string, never>;
};

/** Single visualization item (backend sends an array of these). */
export interface VisualizationData {
  type: VisualizationType;
  title?: string;
  description?: string;
  data: Record<string, unknown>;
  /** Display hierarchy: primary (always visible), secondary (collapsible), advanced (hidden by default). */
  priority?: VisualizationPriority;
}

export type VerificationStatus = "verified" | "skipped" | "failed" | "unknown";

export interface MetadataResult {
  processing_time_ms: number;
  model_used: string;
  verification_passed: boolean;
  verification_status: VerificationStatus;
  verification_scope: string;
  verification_was_checked: boolean;
  /** "deterministic" = exact solver; "llm_fallback" = the AI estimated the answer. */
  solver_type?: "deterministic" | "llm_fallback";
  /** Why the exact solver could not answer (only for llm_fallback). */
  solver_note?: string | null;
  /** True when the user corrected the numbers read from their scenario. */
  reading_edited?: boolean;
  /** True when the explanation describes the numbers before that correction. */
  explanation_stale?: boolean;
}

/** One number the AI read from the scenario; corrections are sent back by id. */
export interface ReadingEntry {
  id: string;
  group: string;
  label: string;
  /** null when the scenario does not give the number (source "missing"). */
  value: number | null;
  /**
   * "text": written in the scenario. "inferred": worked out or chosen from the description.
   * "changed": set by the user after the analysis. "missing": needed for an exact answer but not given.
   * Absent or null: stored before this was recorded.
   */
  source?: "text" | "inferred" | "changed" | "missing" | null;
}

/** Two-player payoffs as a table: each cell holds the entry ids of both payoffs. */
export interface ReadingMatrix {
  row_player: string;
  col_player: string;
  rows: string[];
  cols: string[];
  cells: Array<Array<{ p1: string; p2: string }>>;
}

/** Payoffs of two or more players, one row per outcome. */
export interface ReadingTable {
  players: string[];
  /** The choice of every player, and the entry id of what every player gets, in the order of `players`. */
  rows: Array<{ choices: string[]; entries: string[] }>;
}

export interface Reading {
  entries: ReadingEntry[];
  /** Two players only. Results saved before `table` existed have just this. */
  matrix?: ReadingMatrix | null;
  table?: ReadingTable | null;
}

/** Player id and optional display name for recommendation labels. */
export interface PlayerInfo {
  id: string;
  name?: string;
}

export interface AnalysisResult {
  analysis_id: string;
  classification: ClassificationResult;
  solution: SolutionResult;
  explanation: ExplanationResult;
  interactive_params: Record<string, InteractiveParam>;
  visualization: VisualizationData[];
  metadata: MetadataResult;
  warnings: string[];
  /** Player id and display name for recommendation section (from game context). */
  players?: PlayerInfo[];
  /** Numbers read from the scenario; corrections go to POST /analyze/{id}/reading. */
  reading?: Reading | null;
}
