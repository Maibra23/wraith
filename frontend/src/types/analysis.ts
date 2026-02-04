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
}

export interface ExplanationResult {
  reasoning: string;
  tradeoffs: string;
  assumptions: string[];
}

export interface InteractiveParam {
  current: number;
  min: number;
  max: number;
  step: number;
  label: string;
}

export interface VisualizationData {
  type: string;
  data: {
    rows?: string[];
    cols?: string[];
    cells?: Array<Array<{ p1?: number; p2?: number; [key: string]: number | undefined }>>;
    labels?: string[];
    values?: number[];
    [key: string]: unknown;
  };
}

export interface MetadataResult {
  processing_time_ms: number;
  model_used: string;
  verification_passed: boolean;
}

export interface AnalysisResult {
  analysis_id: string;
  classification: ClassificationResult;
  solution: SolutionResult;
  explanation: ExplanationResult;
  interactive_params: Record<string, InteractiveParam>;
  visualization: VisualizationData;
  metadata: MetadataResult;
}
