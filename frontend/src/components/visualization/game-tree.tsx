"use client";

import * as React from "react";
import { createPortal } from "react-dom";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import { SCREEN_CHART, seriesColors } from "@/lib/chart-colors";
import { PRINT_COLORS } from "@/lib/export/print-styles";
import { formatDisplayNumber } from "@/lib/format-display-number";
import type { GameTreeNode, GameTreeEdge } from "@/types/analysis";

// ─────────────────────────────────────────────────────────────────────────────
// Layout constants
// ─────────────────────────────────────────────────────────────────────────────

const NODE_H = 44;
const NODE_W_TERMINAL = 52;
const NODE_W_MIN = 64;
const NODE_W_MAX = 130;
const LEVEL_GAP_Y = 112;
const NODE_GAP = 32;
const CHAR_W = 6.0;
const PADDING_X = 18;
const MONO = "'JetBrains Mono', ui-monospace, monospace";

function decisionNodeWidth(text: string): number {
  return Math.min(NODE_W_MAX, Math.max(NODE_W_MIN, text.length * CHAR_W + PADDING_X * 2));
}

function clamp(val: number, lo: number, hi: number): number {
  return Math.max(lo, Math.min(val, hi));
}

function trunc(text: string, max: number): string {
  if (!text || text.length <= max) return text;
  return text.slice(0, max - 1) + "\u2026";
}

/** Payoffs of a leaf as "(4, 6)", in the order the backend sends them (see payoffOrder). */
function payoffText(n: GameTreeNode): string {
  const vals = Object.values(n.payoffs ?? {});
  return vals.length ? `(${vals.map((v) => formatDisplayNumber(v)).join(", ")})` : "";
}

// ─────────────────────────────────────────────────────────────────────────────
// Layout  (leaves first, parents centered over children)
// ─────────────────────────────────────────────────────────────────────────────

interface LayoutNode extends GameTreeNode {
  x: number;
  y: number;
  depth: number;
  nw: number;
}

function buildLayout(
  nodes: GameTreeNode[],
  edges: GameTreeEdge[]
): { laid: LayoutNode[]; svgW: number; svgH: number } {
  if (nodes.length === 0) return { laid: [], svgW: 0, svgH: 0 };

  const childMap = new Map<string, string[]>();
  const parentSet = new Set<string>();
  for (const e of edges) {
    if (!childMap.has(e.from)) childMap.set(e.from, []);
    childMap.get(e.from)!.push(e.to);
    parentSet.add(e.to);
  }

  const root = nodes.find((n) => !parentSet.has(n.id)) ?? nodes[0];

  const depthMap = new Map<string, number>();
  const bfsOrder: string[] = [];
  const q: string[] = [root.id];
  depthMap.set(root.id, 0);
  while (q.length) {
    const cur = q.shift()!;
    bfsOrder.push(cur);
    for (const c of childMap.get(cur) ?? []) {
      if (!depthMap.has(c)) {
        depthMap.set(c, depthMap.get(cur)! + 1);
        q.push(c);
      }
    }
  }

  let maxD = 0;
  for (const id of bfsOrder) maxD = Math.max(maxD, depthMap.get(id)!);

  // Each node reserves room for itself and for the action label on the edge into it,
  // so sibling labels never overlap
  const incomingLabel = new Map<string, string>();
  for (const e of edges) incomingLabel.set(e.to, trunc(e.action, 16));
  const widths = new Map<string, number>();
  for (const n of nodes) {
    const own = n.is_terminal
      ? Math.max(NODE_W_TERMINAL, payoffText(n).length * 6.2 + 16)
      : decisionNodeWidth(n.player ?? n.label ?? "");
    const label = incomingLabel.get(n.id) ?? "";
    widths.set(n.id, Math.max(own, label.length * 6.5 + 20));
  }

  // Leaves get slots left to right in tree order (whatever their depth, so a move that ends
  // the game early stays next to its siblings); parents sit centered over their children
  const posX = new Map<string, number>();
  let cursor = NODE_GAP;
  const place = (id: string) => {
    const children = (childMap.get(id) ?? []).filter((c) => depthMap.get(c) === (depthMap.get(id) ?? 0) + 1);
    if (children.length === 0) {
      const w = widths.get(id) ?? NODE_W_MIN;
      posX.set(id, cursor + w / 2);
      cursor += w + NODE_GAP;
      return;
    }
    children.forEach(place);
    const xs = children.map((c) => posX.get(c) ?? 0);
    posX.set(id, xs.reduce((a, b) => a + b, 0) / xs.length);
  };
  place(root.id);
  for (const id of bfsOrder) {
    if (!posX.has(id)) {
      const w = widths.get(id) ?? NODE_W_MIN;
      posX.set(id, cursor + w / 2);
      cursor += w + NODE_GAP;
    }
  }

  const svgW = Math.max(cursor + NODE_GAP, 280);
  const svgH = Math.max((maxD + 1) * LEVEL_GAP_Y + NODE_H * 2 + 24, 180);

  const laid: LayoutNode[] = nodes.map((n) => ({
    ...n,
    x: posX.get(n.id) ?? 0,
    y: (depthMap.get(n.id) ?? 0) * LEVEL_GAP_Y + NODE_H,
    depth: depthMap.get(n.id) ?? 0,
    nw: widths.get(n.id) ?? NODE_W_MIN,
  }));

  return { laid, svgW, svgH };
}

// ─────────────────────────────────────────────────────────────────────────────
// Player colors
// ─────────────────────────────────────────────────────────────────────────────

/** Colours of the tree. The PDF keeps the values it always had. */
function treeColors(printMode?: boolean) {
  return printMode
    ? {
        players: ["#3b82f6", "#22c55e", "#f59e0b", "#a855f7", "#ec4899"],
        pill: "rgba(13,13,15,0.95)",
        node: "rgba(28,28,32,0.92)",
        nodeEq: "rgba(59,130,246,0.14)",
        path: "#3b82f6",
        pathText: "#60a5fa",
        payoffEq: "#93c5fd",
        payoff: "#a1a1aa",
        best: "#a1a1aa",
        other: "#3f3f46",
        noPlayer: "#71717a",
        caption: "#71717a",
        chance: "#52525b",
        belief: (p: number) => (p >= 0.7 ? "#22c55e" : p >= 0.4 ? "#eab308" : "#ef4444"),
      }
    : {
        players: seriesColors(),
        pill: SCREEN_CHART.background,
        node: SCREEN_CHART.background,
        nodeEq: SCREEN_CHART.elevated,
        path: SCREEN_CHART.text,
        pathText: SCREEN_CHART.text,
        payoffEq: SCREEN_CHART.text,
        payoff: SCREEN_CHART.muted,
        best: SCREEN_CHART.muted,
        other: SCREEN_CHART.axis,
        noPlayer: SCREEN_CHART.muted,
        caption: SCREEN_CHART.muted,
        chance: SCREEN_CHART.muted,
        belief: (p: number) => (p >= 0.7 ? SCREEN_CHART.success : p >= 0.4 ? SCREEN_CHART.warning : SCREEN_CHART.danger),
      };
}

// ─────────────────────────────────────────────────────────────────────────────
// SVG sub-components
// ─────────────────────────────────────────────────────────────────────────────

/** Monospaced code pill rendered in SVG — for edge action codes. */
function CodePill({
  x, y, code, fill, background, weight = 600,
}: {
  x: number; y: number; code: string; fill: string; background: string; weight?: number;
}) {
  const bw = Math.max(code.length * 6.5 + 12, 22);
  const bh = 15;
  return (
    <g>
      <rect
        x={x - bw / 2} y={y - bh + 3}
        width={bw} height={bh}
        rx={4}
        fill={background}
        stroke={fill}
        strokeWidth={0.75}
        strokeOpacity={0.5}
      />
      <text
        x={x} y={y}
        textAnchor="middle"
        fontSize={9}
        fontWeight={weight}
        fontFamily={MONO}
        fill={fill}
      >
        {code}
      </text>
    </g>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Tooltip  — portal to document.body so GlassCard's backdrop-filter / framer-
// motion transforms don't create a containing block that clips position:fixed
// ─────────────────────────────────────────────────────────────────────────────

interface TipState {
  vx: number;
  vy: number;
  code: string;
  codeColor: string;
  title: string;
  lines: string[];
  prob?: number;
  isEq?: boolean;
}

function Tooltip({ t, printMode }: { t: TipState; printMode?: boolean }) {
  const W = 240;
  const MARGIN = 10;
  const vw = typeof window !== "undefined" ? window.innerWidth : 800;
  const vh = typeof window !== "undefined" ? window.innerHeight : 600;

  const left = clamp(t.vx - W / 2, MARGIN, vw - W - MARGIN);
  const top = t.vy > 140 ? t.vy - 120 : t.vy + 22;

  const el = (
    <div
      style={{
        position: "fixed",
        left,
        top: clamp(top, MARGIN, vh - MARGIN),
        width: W,
        zIndex: 9999,
        pointerEvents: "none",
        ...(printMode ? { backgroundColor: PRINT_COLORS.background, border: `1px solid ${PRINT_COLORS.border}`, borderRadius: "0.75rem", padding: 14, boxShadow: "0 4px 6px -1px rgb(0 0 0 / 0.1)" } : {}),
      }}
      className={cn(!printMode && "rounded-xl border border-line-strong bg-background-elevated p-3.5")}
    >
      <div className="flex items-start gap-2 mb-2">
        <span
          className="shrink-0 rounded px-1.5 py-0.5 text-xs font-mono font-bold leading-tight"
          style={{ color: t.codeColor, background: `color-mix(in srgb, ${t.codeColor} 13%, transparent)` }}
        >
          {t.code}
        </span>
        <span className={cn("min-w-0 text-xs font-medium leading-snug break-words", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>
          {t.title}
        </span>
      </div>

      {t.lines.map((line, i) => (
        <p key={i} className={cn("text-xs leading-relaxed mt-0.5", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>{line}</p>
      ))}

      {t.prob != null && (
        <div className="mt-2.5">
          <div className={cn("flex justify-between text-xs mb-1", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
            <span>Posterior confidence</span>
            <span className="font-mono">{Math.round(t.prob * 100)}%</span>
          </div>
          <div className={cn("h-1.5 rounded-full overflow-hidden", !printMode && "bg-background")} style={printMode ? { backgroundColor: "#e5e7eb" } : undefined}>
            <div
              className="h-full rounded-full"
              style={{
                width: `${Math.round(t.prob * 100)}%`,
                background: treeColors(printMode).belief(t.prob),
              }}
            />
          </div>
        </div>
      )}

      {t.isEq && (
        <div className={cn("mt-2 flex items-center gap-1.5 text-xs font-semibold", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.accent.primary } : undefined}>
          <span className="text-[8px]">&#9670;</span>
          <span>Equilibrium path</span>
        </div>
      )}
    </div>
  );

  // Portal to document.body — escapes GlassCard's backdrop-filter / motion.div
  // transform containing block that would otherwise clip position:fixed
  if (typeof document === "undefined") return null;
  return createPortal(el, document.body);
}

// ─────────────────────────────────────────────────────────────────────────────
// Legend pills above SVG
// ─────────────────────────────────────────────────────────────────────────────


// ─────────────────────────────────────────────────────────────────────────────
// GameTree
// ─────────────────────────────────────────────────────────────────────────────

interface GameTreeProps {
  nodes: GameTreeNode[];
  edges: GameTreeEdge[];
  /** Player names in the order leaf payoffs are listed */
  payoffOrder?: string[];
  /** Extra context, e.g. "Showing 6 of 11 possible first moves" */
  note?: string | null;
  className?: string;
  printMode?: boolean;
}

const ZOOM_MIN = 0.3;
const ZOOM_MAX = 3.0;
const ZOOM_STEP = 0.25;

export function GameTree({ nodes, edges, payoffOrder, note, className, printMode = false }: GameTreeProps) {
  const { laid, svgW, svgH: printH } = React.useMemo(() => buildLayout(nodes, edges), [nodes, edges]);
  // On screen the drawing ends just below the lowest node; the PDF keeps its old height
  const svgH = printMode ? printH : Math.max(...laid.map((n) => n.y), 0) + NODE_H;

  const nodeMap = React.useMemo(() => {
    const m = new Map<string, LayoutNode>();
    for (const n of laid) m.set(n.id, n);
    return m;
  }, [laid]);

  const colors = React.useMemo(() => treeColors(printMode), [printMode]);

  // Stable player → color mapping
  const colorPalette = React.useMemo(() => {
    const m = new Map<string, string>();
    let i = 0;
    for (const n of nodes) {
      // On screen a chance move is not a player and takes no player colour
      if (!printMode && n.player === "Chance") m.set(n.player, colors.chance);
      else if (n.player && !m.has(n.player)) m.set(n.player, colors.players[i++ % colors.players.length]);
    }
    return m;
  }, [nodes, colors, printMode]);

  const [tip, setTip] = React.useState<TipState | null>(null);

  // ── Zoom & pan state ──
  const [zoom, setZoom] = React.useState(1);
  const [pan, setPan] = React.useState({ x: 0, y: 0 });
  const [isPanningState, setIsPanning] = React.useState(false);
  const panStart = React.useRef({ x: 0, y: 0, panX: 0, panY: 0 });
  const containerRef = React.useRef<HTMLDivElement>(null);

  // Reset zoom/pan when tree data changes
  React.useEffect(() => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  }, [nodes, edges]);

  function handleZoomIn() {
    setZoom((z) => Math.min(ZOOM_MAX, z + ZOOM_STEP));
  }
  function handleZoomOut() {
    setZoom((z) => Math.max(ZOOM_MIN, z - ZOOM_STEP));
  }
  function handleZoomReset() {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  }

  // Mouse wheel zoom (ctrl/meta + wheel or plain wheel)
  function handleWheel(e: React.WheelEvent) {
    e.preventDefault();
    const delta = e.deltaY > 0 ? -ZOOM_STEP : ZOOM_STEP;
    setZoom((z) => clamp(z + delta, ZOOM_MIN, ZOOM_MAX));
  }

  // Pan via mouse drag
  function handlePointerDown(e: React.PointerEvent) {
    // Only pan with middle-click or when holding space (detected via cursor style)
    // For simplicity, allow any drag on the SVG background
    if (e.button !== 0 && e.button !== 1) return;
    setIsPanning(true);
    panStart.current = { x: e.clientX, y: e.clientY, panX: pan.x, panY: pan.y };
    (e.target as HTMLElement).setPointerCapture?.(e.pointerId);
  }
  function handlePointerMove(e: React.PointerEvent) {
    if (!isPanningState) return;
    const dx = e.clientX - panStart.current.x;
    const dy = e.clientY - panStart.current.y;
    setPan({ x: panStart.current.panX + dx, y: panStart.current.panY + dy });
  }
  function handlePointerUp() {
    setIsPanning(false);
  }

  // Dismiss tooltip on Escape; clear on unmount (portal cleanup)
  React.useEffect(() => {
    const h = (e: KeyboardEvent) => { if (e.key === "Escape") setTip(null); };
    window.addEventListener("keydown", h);
    return () => {
      window.removeEventListener("keydown", h);
      setTip(null);
    };
  }, []);

  // Viewport coords from mouse or touch event
  function vpos(e: React.MouseEvent | React.TouchEvent): { vx: number; vy: number } {
    if ("touches" in e && e.touches.length > 0) {
      return { vx: e.touches[0].clientX, vy: e.touches[0].clientY };
    }
    const me = e as React.MouseEvent;
    return { vx: me.clientX, vy: me.clientY };
  }

  if (laid.length === 0) {
    const EmptyWrap = printMode ? "div" : GlassCard;
    const emptyStyle = printMode ? { backgroundColor: "#f9fafb", border: `1px solid ${PRINT_COLORS.border}`, borderRadius: "0.75rem", color: PRINT_COLORS.text.muted } : undefined;
    return (
      <EmptyWrap className={cn("p-8 text-center text-sm", !printMode && "text-foreground-muted", className)} style={emptyStyle}>
        No game tree data available.
      </EmptyWrap>
    );
  }

  const needsZoom = svgW > 600 || svgH > 520 || laid.length > 8;
  const zoomPct = Math.round(zoom * 100);

  const Wrapper = printMode ? "div" : GlassCard;
  const wrapperStyle = printMode ? { backgroundColor: "#f9fafb", border: `1px solid ${PRINT_COLORS.border}`, borderRadius: "0.75rem" } : undefined;

  return (
    <Wrapper className={cn("p-4", className)} style={wrapperStyle}>
      <div className={cn("mb-2 space-y-0.5", printMode ? "text-[11px]" : "text-xs")} role="note">
        {payoffOrder && payoffOrder.length > 0 && (
          <p className={cn(!printMode && "text-foreground-muted")}>
            Leaves show payoffs as ({payoffOrder.join(", ")})
          </p>
        )}
        {printMode ? (
          <p>
            <span className="font-medium" style={{ color: "#60a5fa" }}>Blue path</span> = equilibrium play
            {" \u00b7 "}solid grey = best reply off that path{" \u00b7 "}dashed = not chosen
          </p>
        ) : (
          <p className="text-foreground-muted">
            <span className="font-medium text-foreground">Thick line</span> = equilibrium play
            {" \u00b7 "}thin solid line = best reply off that path{" \u00b7 "}dashed line = not chosen
          </p>
        )}
        {note && <p className={cn("italic", !printMode && "text-foreground-muted")}>{note}</p>}
      </div>

      {/* Zoom controls */}
      {needsZoom && (
        <div className="flex items-center gap-1.5 mb-2">
          <button
            onClick={handleZoomOut}
            className="w-7 h-7 flex items-center justify-center rounded-md border border-line bg-background-elevated text-foreground hover:bg-accent hover:text-foreground transition-colors text-sm font-mono"
            title="Zoom out"
            aria-label="Zoom out"
          >
            &minus;
          </button>
          <button
            onClick={handleZoomReset}
            className="h-7 px-2 flex items-center justify-center rounded-md border border-line bg-background-elevated text-foreground-muted hover:bg-accent hover:text-foreground transition-colors text-xs font-mono"
            title="Reset zoom"
            aria-label="Reset zoom"
          >
            {zoomPct}%
          </button>
          <button
            onClick={handleZoomIn}
            className="w-7 h-7 flex items-center justify-center rounded-md border border-line bg-background-elevated text-foreground hover:bg-accent hover:text-foreground transition-colors text-sm font-mono"
            title="Zoom in"
            aria-label="Zoom in"
          >
            +
          </button>
          <span className={cn("text-foreground-muted ml-1.5", printMode ? "text-[10px]" : "text-xs")}>Scroll to zoom &middot; Drag to pan</span>
        </div>
      )}

      <div
        ref={containerRef}
        className="overflow-hidden rounded-lg"
        style={{ cursor: isPanningState ? "grabbing" : needsZoom ? "grab" : "default" }}
        onMouseLeave={() => { setTip(null); setIsPanning(false); }}
        onWheel={needsZoom ? handleWheel : undefined}
        onPointerDown={needsZoom ? handlePointerDown : undefined}
        onPointerMove={needsZoom ? handlePointerMove : undefined}
        onPointerUp={needsZoom ? handlePointerUp : undefined}
        onPointerCancel={needsZoom ? handlePointerUp : undefined}
      >
        <svg
          viewBox={`0 0 ${svgW} ${svgH}`}
          className="w-full"
          style={{
            minWidth: 280,
            maxHeight: needsZoom ? undefined : 520,
            transform: needsZoom ? `scale(${zoom}) translate(${pan.x / zoom}px, ${pan.y / zoom}px)` : undefined,
            transformOrigin: "center center",
            transition: isPanningState ? "none" : "transform 0.15s ease-out",
          }}
          role="img"
          aria-label="Game tree showing sequential decisions and equilibrium path"
        >
          {/* ── Edges ── */}
          {edges.map((e, i) => {
            const from = nodeMap.get(e.from);
            const to = nodeMap.get(e.to);
            if (!from || !to) return null;

            const isEq = !!e.is_equilibrium_path;
            const isBest = !isEq && !!e.is_best_response;
            const code = trunc(e.action, 16);
            const rawColor = colorPalette.get(from.player ?? "") ?? colors.payoff;
            const codeColor = isEq ? colors.pathText : rawColor;
            const strokeColor = isEq ? colors.path : isBest ? colors.best : colors.other;

            const x1 = from.x, y1 = from.y + NODE_H / 2;
            const x2 = to.x,   y2 = to.y - NODE_H / 2;

            // Action label at 60% (nearer the child, where siblings are spread out), belief at 80%.
            // Without a second label it moves further down, so long sibling labels stay apart.
            const at = printMode || e.belief_label || e.probability != null ? 0.6 : 0.78;
            const ax = x1 + (x2 - x1) * at, ay = y1 + (y2 - y1) * at;
            const bx = x1 + (x2 - x1) * 0.82, by = y1 + (y2 - y1) * 0.82;

            const hasBelief = !!e.belief_label;
            const prob = e.belief_probability ?? 0.5;
            const dotColor = colors.belief(prob);

            function onEdgeEnter(ev: React.MouseEvent | React.TouchEvent) {
              const { vx, vy } = vpos(ev);
              const fromNode = nodeMap.get(e.from);
              const toNode   = nodeMap.get(e.to);
              const fromLabel = fromNode?.player ?? fromNode?.label ?? "?";
              const toLabel   = toNode?.is_terminal
                ? (payoffText(toNode) || "outcome")
                : (toNode?.player ?? toNode?.label ?? "?");

              const lines = [
                `Full action: \u201c${e.action}\u201d`,
                `From: ${fromLabel}`,
                `To: ${toLabel}`,
              ];
              if (e.probability != null && !hasBelief) {
                lines.push(`Probability: ${Math.round(e.probability * 100)}%`);
              }
              if (isEq) {
                lines.push("This action is on the equilibrium path");
              } else if (isBest) {
                lines.push("Best reply here, though this point is not reached in equilibrium");
              }
              if (hasBelief) {
                lines.push(e.belief_label ?? "");
              }
              setTip({ vx, vy, code, codeColor, title: e.action, lines, isEq });
            }

            function onBeliefEnter(ev: React.MouseEvent | React.TouchEvent) {
              const { vx, vy } = vpos(ev);
              setTip({
                vx, vy,
                code: "b",
                codeColor: dotColor,
                title: e.belief_label ?? "Posterior belief",
                lines: [
                  `After observing: \u201c${e.action}\u201d`,
                  "Receiver\u2019s updated belief about sender type",
                ],
                prob,
                isEq,
              });
            }

            return (
              <g key={`e-${i}`}>
                {/* Visible edge line */}
                <line
                  x1={x1} y1={y1} x2={x2} y2={y2}
                  stroke={strokeColor}
                  strokeWidth={isEq ? 2.5 : 1.5}
                  strokeDasharray={isEq || isBest ? undefined : "5 3"}
                />
                {/* Wide invisible hit-area for easier hovering */}
                <line
                  x1={x1} y1={y1} x2={x2} y2={y2}
                  stroke="transparent"
                  strokeWidth={14}
                  style={{ cursor: "default" }}
                  onMouseEnter={onEdgeEnter}
                  onTouchStart={onEdgeEnter}
                />

                {/* Symbolic action code */}
                <CodePill background={colors.pill} x={ax} y={ay} code={code} fill={codeColor} weight={isEq ? 700 : 500} />

                {/* Probability (non-signaling) */}
                {e.probability != null && !hasBelief && (
                  <CodePill
                    background={colors.pill}
                    x={bx} y={by}
                    code={`${Math.round(e.probability * 100)}%`}
                    fill={colors.chance}
                    weight={400}
                  />
                )}

                {/* Belief after this message (signaling games with sender types) */}
                {hasBelief && (
                  <g style={{ cursor: "default" }} onMouseEnter={onBeliefEnter} onTouchStart={onBeliefEnter}>
                    <CodePill
                      background={colors.pill}
                      x={bx} y={by}
                      code={trunc((e.belief_label ?? "").replace(/^.*believes:\s*/, ""), 26)}
                      fill={dotColor}
                      weight={500}
                    />
                  </g>
                )}
              </g>
            );
          })}

          {/* ── Nodes ── */}
          {laid.map((n) => {
            const isTerm = !!n.is_terminal;
            const isEq   = !!n.is_equilibrium_path;
            const color  = colorPalette.get(n.player ?? "") ?? colors.noPlayer;
            const halfW  = n.nw / 2;
            const halfH  = NODE_H / 2;

            function onNodeEnter(ev: React.MouseEvent | React.TouchEvent) {
              const { vx, vy } = vpos(ev);
              if (isTerm) {
                const entries = Object.entries(n.payoffs ?? {});
                const lines: string[] = [];
                if (entries.length) {
                  lines.push(""); // spacer
                  for (const [p, v] of entries) {
                    lines.push(`  ${p}: ${typeof v === "number" ? formatDisplayNumber(v) : v}`);
                  }
                } else {
                  lines.push("No payoff data available");
                }
                setTip({
                  vx, vy,
                  code: "end",
                  codeColor: isEq ? colors.pathText : colors.noPlayer,
                  title: n.label ?? "Outcome",
                  lines,
                  isEq,
                });
              } else {
                // Find outgoing edge actions for this decision node
                const outActions = edges
                  .filter((e) => e.from === n.id)
                  .map((e) => e.action);
                const lines: string[] = [];
                lines.push(`Player: ${n.player ?? "Unknown"}`);
                if (n.label && n.label !== n.player) {
                  lines.push(`Role: ${n.label}`);
                }
                if (outActions.length > 0) {
                  lines.push(`Available actions: ${outActions.join(", ")}`);
                }
                setTip({
                  vx, vy,
                  code: n.player ?? "?",
                  codeColor: color,
                  title: "Decision node",
                  lines,
                  isEq,
                });
              }
            }

            return (
              <g
                key={n.id}
                style={{ cursor: "default" }}
                onMouseEnter={onNodeEnter}
                onTouchStart={onNodeEnter}
              >
                {/* Node shape */}
                {isTerm ? (
                  <rect
                    x={n.x - halfW} y={n.y - halfH}
                    width={n.nw} height={NODE_H}
                    rx={6}
                    fill={isEq ? colors.nodeEq : colors.node}
                    stroke={isEq ? colors.path : colors.other}
                    strokeWidth={isEq ? 2 : 1}
                  />
                ) : (
                  <ellipse
                    cx={n.x} cy={n.y}
                    rx={halfW} ry={halfH}
                    fill={isEq ? colors.nodeEq : colors.node}
                    stroke={color}
                    strokeWidth={isEq ? 2.2 : 1.5}
                  />
                )}

                {/* Decision node — player name + situation label */}
                {!isTerm && (
                  <>
                    {n.player && (
                      <text
                        x={n.x} y={n.y - 7}
                        textAnchor="middle"
                        fontSize={9} fontWeight={700}
                        fill={color}
                      >
                        {trunc(n.player, 14)}
                      </text>
                    )}
                    <text
                      x={n.x} y={n.y + (n.player ? 8 : 2)}
                      textAnchor="middle"
                      fontSize={8.5}
                      fill={colors.caption}
                    >
                      {/* "after <move>" repeats the edge label above and gets cut off in the
                          node; say what the node is, and keep the full text on hover */}
                      <title>{n.label ?? ""}</title>
                      {/^after\s/i.test(n.label ?? "") ? "responds" : trunc(n.label ?? "", 16)}
                    </text>
                  </>
                )}

                {/* Terminal node: its payoffs */}
                {isTerm && (
                  <text
                    x={n.x} y={n.y + 4}
                    textAnchor="middle"
                    fontSize={10.5} fontWeight={isEq ? 700 : 500}
                    fontFamily={MONO}
                    fill={isEq ? colors.payoffEq : colors.payoff}
                  >
                    {payoffText(n) || "?"}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      </div>

      {/* Floating tooltip — rendered outside SVG to avoid clip issues */}
      {tip && <Tooltip t={tip} printMode={printMode} />}

      {needsZoom && zoom !== 1 && (
        <p className={cn("text-foreground-muted mt-1.5 text-center", printMode ? "text-[10px]" : "text-xs")}>
          Viewing at {zoomPct}%. Click the percentage to reset.
        </p>
      )}
    </Wrapper>
  );
}
