"use client";

import * as React from "react";
import { PayoffBoard } from "@/components/visualization/payoff-board";
import { PayoffMatrix, equilibriumMarks, type MatrixMark } from "@/components/visualization/payoff-matrix";
import { LazyPayoffChart } from "@/components/visualization/lazy-chart";
import { GameTree } from "@/components/visualization/game-tree";
import { ParetoFrontier } from "@/components/visualization/pareto-frontier";
import { StrategyTimeline } from "@/components/visualization/strategy-timeline";
import { StrategySimplex } from "@/components/visualization/strategy-simplex";
import { ShapleyBreakdown } from "@/components/visualization/shapley-breakdown";
import { BidStrategyChart } from "@/components/visualization/bid-strategy-chart";
import { cn } from "@/lib/utils";
import { seriesColors } from "@/lib/chart-colors";
import { PRINT_COLORS } from "@/lib/export/print-styles";
import type {
  VisualizationData,
  EquilibriumResult,
  VisualizationType,
  VisualizationPriority,
  GameTreeNode,
  GameTreeEdge,
} from "@/types/analysis";
import { ChevronDown, ChevronRight, BarChart3, HelpCircle } from "lucide-react";

interface VisualizationTabsProps {
  data: VisualizationData[] | VisualizationData | null;
  equilibrium?: EquilibriumResult | null;
  /** When set (e.g. from recommendation hover), matrix pulses this cell */
  highlightedEquilibrium?: EquilibriumResult | null;
  className?: string;
  /** Total count for section header badge (e.g. "1 of 3") */
  onCountChange?: (visible: number, total: number) => void;
  /** Shown right under the first chart, before the charts that are folded away. */
  afterPrimary?: React.ReactNode;
}

const TYPE_LABELS: Record<VisualizationType, string> = {
  matrix: "Matrix",
  bar: "Chart",
  game_tree: "Game Tree",
  pareto_frontier: "Pareto Frontier",
  timeline: "Timeline",
  strategy_simplex: "Probability Distribution (Advanced)",
  shapley_breakdown: "Shapley Values",
  bid_strategy: "Bidding Strategy",
  none: "None",
};

/** User-centric explanations for each visualization type. Shown below the chart to help users interpret results. */
const TYPE_EXPLANATIONS: Record<VisualizationType, { how: string; why: string }> = {
  matrix: {
    how: "The circle marks the player who picks a row, the square the player who picks a column. Each cell shows what both get, row player first. An underlined number is that player's best reply to the other's choice. A bold frame marks an equilibrium: neither player gains by switching on their own. It is stable, not necessarily the best outcome for either player.",
    why: "Use this to see whether your best choice depends on the other side's choice, or if one choice is always better.",
  },
  bar: {
    how: "Bars compare values across players or situations; the title says what is measured (payoffs, bids or gains).",
    why: "Quickly see who benefits most, or which choice pays more in each situation.",
  },
  game_tree: {
    how: "Read from the top: each level is one player's move. Thick lines show what happens in equilibrium, thin solid lines each responder's best reply elsewhere, dashed lines the moves not chosen. Leaves show the final payoffs in the order stated above the tree.",
    why: "See why the first mover chooses as they do: they anticipate how the other side will reply to each move.",
  },
  pareto_frontier: {
    how: "The line is every way to split the value at stake with nothing wasted. The star is the agreed split; the diamond is where each side ends up if there is no deal. Small points are offers mentioned in the scenario.",
    why: "See whether the recommended deal is fair and how much room exists for negotiation.",
  },
  timeline: {
    how: "Running totals for one player under three paths: keep cooperating, cheat once and then face mutual defection, or never cooperate.",
    why: "Cheating wins the first round but loses over time, which is why cooperation can last when the game repeats.",
  },
  strategy_simplex: {
    how: "This shows the optimal mix of actions when randomizing. Higher bars mean you should choose that action more often.",
    why: "When no single strategy is always best, this shows the ideal randomization to keep opponents guessing.",
  },
  shapley_breakdown: {
    how: "Each player's fair share (Shapley value): their average contribution to every group they could join. For cost sharing it is each person's payment; for voting, their share of voting power.",
    why: "A split everyone can accept as fair, based on what each person actually adds.",
  },
  bid_strategy: {
    how: "This curve shows the optimal bid for any given valuation. Points mark where each bidder falls on the strategy curve.",
    why: "Find the sweet spot between bidding too high (overpaying) and too low (losing the auction).",
  },
  none: { how: "", why: "" },
};

/** Normalise backend response: accept single object (legacy) or array. Preserve priority; assign default when missing. */
export function normaliseViz(
  raw: VisualizationData[] | VisualizationData | null,
  equilibrium?: EquilibriumResult | null
): VisualizationData[] {
  if (!raw) return [];

  const arr = Array.isArray(raw) ? raw : [raw];
  let filtered = arr.filter((v) => v.type !== "none");

  // The backend decides which charts fit each game type; a generic payoff bar is no longer
  // added here (it showed raw player ids, and repeated games deliberately omit it).
  void equilibrium;

  // Assign default priority when missing: first = primary, rest = secondary (legacy fallback)
  const hasPriority = filtered.some((v) => v.priority != null);
  if (!hasPriority && filtered.length > 0) {
    filtered = filtered.map((v, i) => ({
      ...v,
      priority: (i === 0 ? "primary" : "secondary") as VisualizationPriority,
    }));
  }

  // Sort by priority order: primary first, then secondary, then advanced
  const order: Record<VisualizationPriority, number> = {
    primary: 0,
    secondary: 1,
    advanced: 2,
  };
  filtered.sort((a, b) => {
    const pA = a.priority ?? "secondary";
    const pB = b.priority ?? "secondary";
    return order[pA] - order[pB];
  });

  return filtered;
}

export function renderVisualization(
  viz: VisualizationData,
  equilibrium?: EquilibriumResult | null,
  highlightedEquilibrium?: EquilibriumResult | null,
  printMode?: boolean
): React.ReactNode {
  const d = viz.data as Record<string, unknown>;

  switch (viz.type) {
    case "matrix": {
      const rows = d.rows as string[] | undefined;
      const cols = d.cols as string[] | undefined;
      const cells = d.cells as Array<Array<{ p1?: number; p2?: number; [key: string]: number | undefined }>> | undefined;

      // Validate matrix structure
      const hasMatrix =
        Array.isArray(rows) &&
        Array.isArray(cols) &&
        Array.isArray(cells);

      if (!hasMatrix) {
        return <EmptyState message="No matrix data for this analysis." printMode={printMode} />;
      }

      // Validate dimensions: cells should have same number of rows as rows array,
      // and each cell row should have same number of columns as cols array
      const validDimensions =
        rows.length > 0 &&
        cols.length > 0 &&
        cells.length === rows.length &&
        cells.every((cellRow) => Array.isArray(cellRow) && cellRow.length === cols.length);

      // Pad missing cells with empty objects
      const allCells = validDimensions ? cells : rows.map((_, i) => cols.map((_, j) => cells[i]?.[j] ?? {}));
      const player1Id = d.player1_id as string | undefined;
      const player2Id = d.player2_id as string | undefined;
      const extraPlayers = d.extra_players as Array<{ id: string; name: string; actions: string[]; fixed_action: string }> | undefined;
      const marks = d.equilibria as MatrixMark[] | undefined;

      if (printMode) {
        return (
          <PayoffMatrix
            rows={rows}
            cols={cols}
            cells={allCells}
            equilibrium={equilibrium}
            pulseEquilibrium={highlightedEquilibrium}
            player1Id={player1Id}
            player2Id={player2Id}
            player1Label={d.player1_label as string}
            player2Label={d.player2_label as string}
            extraPlayers={extraPlayers}
            marks={marks}
            printMode
          />
        );
      }

      const shownMarks = marks ?? equilibriumMarks(equilibrium, rows, cols, player1Id, player2Id);
      return (
        <div className="space-y-2">
          <PayoffBoard
            rows={rows}
            cols={cols}
            cells={allCells}
            marks={shownMarks}
            player1Label={(d.player1_label as string | undefined) ?? "Player 1"}
            player2Label={(d.player2_label as string | undefined) ?? "Player 2"}
            extraPlayers={extraPlayers}
            pulse={!!highlightedEquilibrium}
          />
          {shownMarks.some((m) => m.label === "Sustained by repetition") && (
            <p className="text-center text-sm text-foreground-muted">
              Stable only because the game repeats: cheating now would cost future cooperation.
            </p>
          )}
          {!!extraPlayers?.length && (
            <p className="text-center text-sm text-foreground-muted">
              The full game has {2 + extraPlayers.length} players. Results may differ under other fixed strategies.
            </p>
          )}
        </div>
      );
    }

    case "bar": {
      const labels = d.labels as string[] | undefined;
      const values = d.values as number[] | undefined;
      const series = d.series as Array<{ name: string; values: number[] }> | undefined;
      const valueLabel = (d.value_label as string | undefined) ?? "Payoff";
      if (!Array.isArray(labels) || (!Array.isArray(values) && !Array.isArray(series))) {
        return <EmptyState message="No chart data for this analysis." printMode={printMode} />;
      }
      if (Array.isArray(series) && series.length > 0) {
        // Grouped bars: one bar per series for each label
        const chartData = labels.map((label: string, i: number) => {
          const row: { name: string; [key: string]: string | number } = { name: label };
          series.forEach((s, k) => {
            if (typeof s.values[i] === "number") row[`s${k}`] = s.values[i]; // no bar for a missing value
          });
          return row;
        });
        const colors = printMode ? ["#3b82f6", "#f59e0b", "#22c55e", "#a855f7"] : seriesColors();
        return (
          <LazyPayoffChart
            data={chartData}
            bars={series.map((s, k) => ({ dataKey: `s${k}`, color: colors[k % colors.length], name: s.name }))}
            printMode={printMode}
          />
        );
      }
      const chartData = labels
        .map((label: string, i: number) => ({ name: label, value: values![i] }))
        .filter((bar) => typeof bar.value === "number");
      return (
        <LazyPayoffChart
          data={chartData}
          bars={[{ dataKey: "value", color: seriesColors(printMode)[0], name: valueLabel }]}
          printMode={printMode}
        />
      );
    }

    case "game_tree": {
      const nodes = d.nodes as GameTreeNode[] | undefined;
      const edges = d.edges as GameTreeEdge[] | undefined;
      if (!Array.isArray(nodes) || !Array.isArray(edges)) {
        return <EmptyState message="No game tree data for this analysis." printMode={printMode} />;
      }

      // Validate node/edge references: every edge's from/to should reference existing node IDs
      const nodeIds = new Set(nodes.map((n) => n.id));
      const validEdges = edges.every(
        (edge) => nodeIds.has(edge.from) && nodeIds.has(edge.to)
      );

      if (!validEdges) {
        // Filter out invalid edges rather than failing completely
        const filteredEdges = edges.filter(
          (edge) => nodeIds.has(edge.from) && nodeIds.has(edge.to)
        );
        if (filteredEdges.length === 0) {
          return <EmptyState message="Game tree has no valid connections." printMode={printMode} />;
        }
        return <GameTree nodes={nodes} edges={filteredEdges} payoffOrder={d.payoff_order as string[] | undefined} note={d.note as string | null | undefined} printMode={printMode} />;
      }

      return <GameTree nodes={nodes} edges={edges} payoffOrder={d.payoff_order as string[] | undefined} note={d.note as string | null | undefined} printMode={printMode} />;
    }

    case "pareto_frontier": {
      return (
        <ParetoFrontier
          feasiblePoints={(d.feasible_points ?? []) as Array<{ x: number; y: number; label?: string }>}
          frontierPoints={(d.frontier_points ?? []) as Array<{ x: number; y: number; label?: string }>}
          disagreementPoint={(d.disagreement_point ?? { x: 0, y: 0 }) as { x: number; y: number; label?: string }}
          solutionPoint={(d.solution_point ?? { x: 0, y: 0 }) as { x: number; y: number; label?: string }}
          xLabel={d.x_label as string}
          yLabel={d.y_label as string}
          printMode={printMode}
        />
      );
    }

    case "timeline": {
      const rounds = d.rounds as Array<{ round: number; [key: string]: number | string }> | undefined;
      const players = d.players as string[] | undefined;
      if (!Array.isArray(rounds) || !Array.isArray(players)) {
        return <EmptyState message="No timeline data for this analysis." printMode={printMode} />;
      }
      return (
        <StrategyTimeline
          rounds={rounds}
          players={players}
          metric={d.metric as string}
          printMode={printMode}
        />
      );
    }

    case "strategy_simplex": {
      const mixes = d.mixes as unknown[] | undefined;
      if (!Array.isArray(mixes)) {
        return <EmptyState message="No mixed strategy data for this analysis." printMode={printMode} />;
      }
      return (
        <StrategySimplex
          mixes={mixes as Array<{ player: string; actions: string[]; probabilities: number[] }>}
          expectedPayoffs={d.expected_payoffs as Record<string, number>}
          printMode={printMode}
        />
      );
    }

    case "shapley_breakdown": {
      const players = d.players as unknown[] | undefined;
      if (!Array.isArray(players)) {
        return <EmptyState message="No Shapley value data for this analysis." printMode={printMode} />;
      }
      return (
        <ShapleyBreakdown
          players={players as Array<{ player: string; value: number; percentage: number }>}
          grandCoalitionValue={(d.grand_coalition_value ?? 0) as number}
          totalLabel={d.total_label as string | undefined}
          printMode={printMode}
        />
      );
    }

    case "bid_strategy": {
      const curvePoints = (d.curve_points ?? []) as Array<{ value: number; bid: number }>;
      const bidderPoints = (d.bidder_points ?? []) as Array<{
        label: string;
        value: number;
        bid: number;
      }>;
      if (curvePoints.length === 0 && bidderPoints.length === 0) {
        return <EmptyState message="No bid strategy data for this analysis." printMode={printMode} />;
      }
      return (
        <BidStrategyChart
          curvePoints={curvePoints}
          bidderPoints={bidderPoints}
          xLabel={(d.x_label as string) ?? "Value"}
          yLabel={(d.y_label as string) ?? "Optimal bid"}
          curveType={d.curve_type as string}
          printMode={printMode}
        />
      );
    }

    default:
      return <EmptyState message="Unsupported visualization type." printMode={printMode} />;
  }
}

function EmptyState({ message, printMode }: { message: string; printMode?: boolean }) {
  return (
    <div
      className={cn("rounded-2xl border p-8 text-center text-sm", !printMode && "border-line bg-background-card text-foreground-muted")}
      style={printMode ? { backgroundColor: "#f9fafb", borderColor: PRINT_COLORS.border, color: PRINT_COLORS.text.muted } : undefined}
    >
      {message}
    </div>
  );
}

function VizBlock({
  viz,
  equilibrium,
  highlightedEquilibrium,
  title,
  description,
  layout = "stack",
  explanationCollapsible = false,
}: {
  viz: VisualizationData;
  equilibrium: EquilibriumResult | null | undefined;
  highlightedEquilibrium?: EquilibriumResult | null;
  title?: string;
  description?: string;
  /** On large screens, put explanation beside the chart to use horizontal space */
  layout?: "stack" | "side-by-side";
  /** When true, show explanation behind a "How to read this" toggle (for secondary/advanced) */
  explanationCollapsible?: boolean;
}) {
  const [explanationOpen, setExplanationOpen] = React.useState(false);
  const explanation = TYPE_EXPLANATIONS[viz.type] || { how: "", why: "" };
  const hasExplanation = explanation.how || explanation.why;
  const displayTitle = title ?? viz.title;
  const displayDescription = description ?? viz.description;

  const chartBlock = (
    <>
      {(displayTitle || displayDescription) && (
        <div className="flex flex-wrap items-baseline gap-2 gap-y-0 mb-1.5">
          {displayTitle && (
            <h3 className="text-base font-semibold text-foreground">
              {displayTitle}
            </h3>
          )}
          {displayDescription && (
            <p className="text-sm text-foreground-muted max-w-full">
              {displayDescription}
            </p>
          )}
        </div>
      )}
      {renderVisualization(viz, equilibrium, highlightedEquilibrium)}
    </>
  );

  const explanationContent = hasExplanation && (
    <div className="space-y-1.5 lg:pt-0 pt-2">
      {explanation.how && (
        <p className="text-sm text-foreground-muted leading-relaxed">
          {explanation.how}
        </p>
      )}
      {explanation.why && (
        <p className="text-sm text-foreground-muted leading-relaxed">
          <span className="font-medium text-foreground">Why it matters:</span>{" "}
          {explanation.why}
        </p>
      )}
    </div>
  );

  const explanationBlock =
    hasExplanation &&
    (explanationCollapsible || (viz.type === "matrix" && layout === "side-by-side") ? (
      <div className="pt-2">
        <button
          type="button"
          onClick={() => setExplanationOpen((o) => !o)}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-foreground-muted hover:text-foreground transition-colors focus-ring rounded-sm"
          aria-expanded={explanationOpen}
        >
          {explanationOpen ? (
            <ChevronDown className="h-3.5 w-3.5 shrink-0" />
          ) : (
            <ChevronRight className="h-3.5 w-3.5 shrink-0" />
          )}
          <HelpCircle className="h-3.5 w-3.5 shrink-0" />
          How to read this
        </button>
        {explanationOpen && <div className="mt-2">{explanationContent}</div>}
      </div>
    ) : (
      explanationContent
    ));

  // The board comes straight after the verdict, so its texts go below it
  if (viz.type === "matrix" && layout === "side-by-side") {
    return (
      <div className="space-y-2 text-center">
        <h3 className="sr-only">{displayTitle ?? TYPE_LABELS.matrix}</h3>
        {renderVisualization(viz, equilibrium, highlightedEquilibrium)}
        {displayDescription && <p className="mx-auto max-w-2xl text-sm text-foreground-muted">{displayDescription}</p>}
        <div className="mx-auto max-w-2xl">{explanationBlock}</div>
      </div>
    );
  }

  // Trees are wide: they get the full width, with the explanation below
  if (layout === "side-by-side" && hasExplanation && !explanationCollapsible && viz.type !== "game_tree") {
    return (
      <div className="grid grid-cols-1 lg:grid-cols-[1fr_minmax(220px,280px)] gap-4 lg:gap-6 items-start">
        <div className="min-w-0">{chartBlock}</div>
        <div className="lg:border-l lg:border-line lg:pl-4 lg:sticky lg:top-20">
          {explanationBlock}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {chartBlock}
      {explanationBlock}
    </div>
  );
}

export function VisualizationTabs({
  data,
  equilibrium,
  highlightedEquilibrium,
  className,
  onCountChange,
  afterPrimary,
}: VisualizationTabsProps) {
  const visualizations = React.useMemo(
    () => normaliseViz(data, equilibrium),
    [data, equilibrium]
  );

  const [secondaryOpen, setSecondaryOpen] = React.useState(false);
  const [advancedOpen, setAdvancedOpen] = React.useState(false);

  const primary = visualizations.filter((v) => (v.priority ?? "primary") === "primary");
  const secondary = visualizations.filter((v) => v.priority === "secondary");
  const advanced = visualizations.filter((v) => v.priority === "advanced");

  const visibleCount = primary.length + (secondaryOpen ? secondary.length : 0) + (advancedOpen ? advanced.length : 0);
  const totalCount = visualizations.length;

  const onCountChangeRef = React.useRef(onCountChange);
  React.useEffect(() => {
    onCountChangeRef.current = onCountChange;
  }, [onCountChange]);
  React.useEffect(() => {
    onCountChangeRef.current?.(visibleCount, totalCount);
  }, [visibleCount, totalCount]);

  if (visualizations.length === 0) {
    return (
      <div className={cn("w-full space-y-6", className)}>
        <EmptyState message="No visualizations available for this analysis. Try providing more specific payoff values or scenario details." />
        {afterPrimary}
      </div>
    );
  }

  if (visualizations.length === 1) {
    const viz = visualizations[0];
    return (
      <div className={cn("w-full space-y-6", className)}>
        <VizBlock viz={viz} equilibrium={equilibrium ?? null} highlightedEquilibrium={highlightedEquilibrium ?? null} layout="side-by-side" />
        {afterPrimary}
      </div>
    );
  }

  const primaryViz = primary[0];
  const hasSecondary = secondary.length > 0;
  const hasAdvanced = advanced.length > 0;

  return (
    <div className={cn("w-full space-y-6", className)}>
      {/* Primary: always visible, side-by-side on large screens */}
      {primaryViz && (
        <div className="w-full min-w-0">
          <VizBlock viz={primaryViz} equilibrium={equilibrium ?? null} highlightedEquilibrium={highlightedEquilibrium ?? null} layout="side-by-side" />
        </div>
      )}

      {afterPrimary}

      {/* Secondary: collapsed by default, one-click expand */}
      {hasSecondary && (
        <div className="rounded-2xl border border-line bg-background-card overflow-hidden">
          <button
            type="button"
            onClick={() => setSecondaryOpen((o) => !o)}
            className={cn(
              "w-full flex items-center gap-2 px-4 py-3 text-left text-sm font-medium text-foreground hover:bg-background-elevated transition-colors",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
            )}
            aria-expanded={secondaryOpen}
            aria-controls="viz-secondary-content"
            id="viz-secondary-toggle"
          >
            {secondaryOpen ? (
              <ChevronDown className="h-4 w-4 shrink-0 text-foreground-muted" />
            ) : (
              <ChevronRight className="h-4 w-4 shrink-0 text-foreground-muted" />
            )}
            <BarChart3 className="h-4 w-4 shrink-0 text-foreground-muted" />
            Show more ({secondary.length} {secondary.length === 1 ? "chart" : "charts"})
          </button>
          <div
            id="viz-secondary-content"
            role="region"
            aria-labelledby="viz-secondary-toggle"
            className={cn(
              "border-t border-line transition-all",
              secondaryOpen ? "block" : "hidden"
            )}
          >
            <div className="p-4 space-y-6">
              {secondary.map((viz, i) => (
                <VizBlock
                  key={`${viz.type}-sec-${i}`}
                  viz={viz}
                  equilibrium={equilibrium ?? null}
                  highlightedEquilibrium={highlightedEquilibrium ?? null}
                  explanationCollapsible
                />
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Advanced: hidden behind toggle */}
      {hasAdvanced && (
        <div className="rounded-2xl border border-line bg-background-card overflow-hidden">
          <button
            type="button"
            onClick={() => setAdvancedOpen((o) => !o)}
            className={cn(
              "w-full flex items-center gap-2 px-4 py-3 text-left text-sm font-medium text-foreground-muted hover:bg-background-elevated hover:text-foreground transition-colors",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
            )}
            aria-expanded={advancedOpen}
            aria-controls="viz-advanced-content"
            id="viz-advanced-toggle"
          >
            {advancedOpen ? (
              <ChevronDown className="h-4 w-4 shrink-0" />
            ) : (
              <ChevronRight className="h-4 w-4 shrink-0" />
            )}
            Advanced ({advanced.length}), for users familiar with game theory
          </button>
          <div
            id="viz-advanced-content"
            role="region"
            aria-labelledby="viz-advanced-toggle"
            className={cn(
              "border-t border-line transition-all",
              advancedOpen ? "block" : "hidden"
            )}
          >
            <div className="p-4 space-y-6">
              {advanced.map((viz, i) => (
                <VizBlock
                  key={`${viz.type}-adv-${i}`}
                  viz={viz}
                  equilibrium={equilibrium ?? null}
                  highlightedEquilibrium={highlightedEquilibrium ?? null}
                  title={viz.title ?? TYPE_LABELS[viz.type]}
                  explanationCollapsible
                />
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
