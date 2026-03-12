"use client";

import * as React from "react";
import { createPortal } from "react-dom";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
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

// ─────────────────────────────────────────────────────────────────────────────
// Symbolic mapping  (S1/S2 sender, R1/R2 receiver, T1/T2 terminals)
// ─────────────────────────────────────────────────────────────────────────────

type LegendColorClass = "blue" | "green" | "muted";

interface LegendItem {
  code: string;
  text: string;
  colorClass: LegendColorClass;
}

interface SymbolicMap {
  edgeCode: (e: GameTreeEdge) => string;
  terminalCode: (nodeId: string) => string;
  legend: LegendItem[];
}

function buildSymbolicMap(nodes: GameTreeNode[], edges: GameTreeEdge[]): SymbolicMap {
  const parentSet = new Set<string>(edges.map((e) => e.to));
  const rootId = (nodes.find((n) => !parentSet.has(n.id)) ?? nodes[0])?.id ?? "";
  const terminalIds = new Set(nodes.filter((n) => n.is_terminal).map((n) => n.id));

  // Sender actions — edges from root, in appearance order
  const senderMap = new Map<string, string>();
  let si = 1;
  for (const e of edges) {
    if (e.from === rootId && !senderMap.has(e.action)) {
      senderMap.set(e.action, `S${si++}`);
    }
  }

  // Receiver actions — edges from non-root decision nodes, in appearance order
  const receiverMap = new Map<string, string>();
  let ri = 1;
  for (const e of edges) {
    if (e.from !== rootId && !terminalIds.has(e.from) && !receiverMap.has(e.action)) {
      receiverMap.set(e.action, `R${ri++}`);
    }
  }

  // Terminal codes — preserve BFS order (backend emits nodes in BFS order)
  const terminalMap = new Map<string, string>();
  let ti = 1;
  for (const n of nodes) {
    if (n.is_terminal) terminalMap.set(n.id, `T${ti++}`);
  }

  function edgeCode(e: GameTreeEdge): string {
    if (e.from === rootId) return senderMap.get(e.action) ?? trunc(e.action, 4);
    return receiverMap.get(e.action) ?? trunc(e.action, 4);
  }

  function terminalCode(nodeId: string): string {
    return terminalMap.get(nodeId) ?? "T?";
  }

  // Legend — S first, R second, T last
  const legend: LegendItem[] = [];
  for (const [action, code] of senderMap) {
    legend.push({ code, text: action, colorClass: "blue" });
  }
  for (const [action, code] of receiverMap) {
    legend.push({ code, text: action, colorClass: "green" });
  }
  for (const [id, code] of terminalMap) {
    const n = nodes.find((x) => x.id === id);
    const payStr = n?.payoffs ? `(${Object.values(n.payoffs).map((v) => formatDisplayNumber(v)).join(", ")})` : "";
    legend.push({ code, text: payStr || n?.label || id, colorClass: "muted" });
  }

  return { edgeCode, terminalCode, legend };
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
  const levels = new Map<number, string[]>();
  for (const id of bfsOrder) {
    const d = depthMap.get(id)!;
    maxD = Math.max(maxD, d);
    if (!levels.has(d)) levels.set(d, []);
    levels.get(d)!.push(id);
  }

  const widths = new Map<string, number>();
  for (const n of nodes) {
    widths.set(
      n.id,
      n.is_terminal ? NODE_W_TERMINAL : decisionNodeWidth(n.player ?? n.label ?? "")
    );
  }

  const posX = new Map<string, number>();
  let cursor = NODE_GAP;

  for (const id of levels.get(maxD) ?? []) {
    const w = widths.get(id) ?? NODE_W_MIN;
    posX.set(id, cursor + w / 2);
    cursor += w + NODE_GAP;
  }
  for (let d = maxD - 1; d >= 0; d--) {
    for (const id of levels.get(d) ?? []) {
      const children = childMap.get(id) ?? [];
      if (children.length > 0) {
        const xs = children.map((c) => posX.get(c) ?? 0);
        posX.set(id, xs.reduce((a, b) => a + b, 0) / xs.length);
      } else {
        const w = widths.get(id) ?? NODE_W_MIN;
        posX.set(id, cursor + w / 2);
        cursor += w + NODE_GAP;
      }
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

const PALETTE = ["#3b82f6", "#22c55e", "#f59e0b", "#a855f7", "#ec4899"];

// ─────────────────────────────────────────────────────────────────────────────
// SVG sub-components
// ─────────────────────────────────────────────────────────────────────────────

/** Monospaced code pill rendered in SVG — for edge action codes. */
function CodePill({
  x, y, code, fill, weight = 600,
}: {
  x: number; y: number; code: string; fill: string; weight?: number;
}) {
  const bw = Math.max(code.length * 6.5 + 12, 22);
  const bh = 15;
  return (
    <g>
      <rect
        x={x - bw / 2} y={y - bh + 3}
        width={bw} height={bh}
        rx={4}
        fill="rgba(13,13,15,0.95)"
        stroke={fill}
        strokeWidth={0.75}
        strokeOpacity={0.5}
      />
      <text
        x={x} y={y}
        textAnchor="middle"
        fontSize={9}
        fontWeight={weight}
        fontFamily="ui-monospace, monospace"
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
      className={cn(!printMode && "rounded-xl border border-white/10 bg-[#111113]/95 backdrop-blur-md p-3.5 shadow-2xl")}
    >
      <div className="flex items-start gap-2 mb-2">
        <span
          className="shrink-0 rounded px-1.5 py-0.5 text-[11px] font-mono font-bold leading-tight"
          style={{ color: t.codeColor, background: `${t.codeColor}22` }}
        >
          {t.code}
        </span>
        <span className={cn("min-w-0 text-[11px] font-medium leading-snug break-words", !printMode && "text-zinc-200")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>
          {t.title}
        </span>
      </div>

      {t.lines.map((line, i) => (
        <p key={i} className={cn("text-[10px] leading-relaxed mt-0.5", !printMode && "text-zinc-400")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>{line}</p>
      ))}

      {t.prob != null && (
        <div className="mt-2.5">
          <div className={cn("flex justify-between text-[9px] mb-1", !printMode && "text-zinc-500")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
            <span>Posterior confidence</span>
            <span className="font-mono">{Math.round(t.prob * 100)}%</span>
          </div>
          <div className={cn("h-1.5 rounded-full overflow-hidden", !printMode && "bg-white/10")} style={printMode ? { backgroundColor: "#e5e7eb" } : undefined}>
            <div
              className="h-full rounded-full"
              style={{
                width: `${Math.round(t.prob * 100)}%`,
                background: t.prob >= 0.7 ? "#22c55e" : t.prob >= 0.4 ? "#eab308" : "#ef4444",
              }}
            />
          </div>
        </div>
      )}

      {t.isEq && (
        <div className={cn("mt-2 flex items-center gap-1.5 text-[9px] font-semibold", !printMode && "text-blue-400")} style={printMode ? { color: PRINT_COLORS.accent.primary } : undefined}>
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

const LEGEND_COLORS: Record<LegendColorClass, string> = {
  blue: "#3b82f6",
  green: "#22c55e",
  muted: "#71717a",
};

function Legend({ items, printMode }: { items: LegendItem[]; printMode?: boolean }) {
  if (items.length === 0) return null;
  return (
    <div className="flex flex-wrap gap-1.5 pb-3">
      {items.map(({ code, text, colorClass }) => {
        const color = LEGEND_COLORS[colorClass];
        return (
          <span
            key={code}
            className="inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[10px]"
            style={{ borderColor: `${color}40`, background: `${color}0f` }}
            title={text}
          >
            <span className="font-mono font-bold" style={{ color }}>{code}</span>
            <span className={cn("max-w-[72px] truncate", !printMode && "text-zinc-500")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>{text}</span>
          </span>
        );
      })}
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// GameTree
// ─────────────────────────────────────────────────────────────────────────────

interface GameTreeProps {
  nodes: GameTreeNode[];
  edges: GameTreeEdge[];
  className?: string;
  printMode?: boolean;
}

const ZOOM_MIN = 0.3;
const ZOOM_MAX = 3.0;
const ZOOM_STEP = 0.25;

export function GameTree({ nodes, edges, className, printMode = false }: GameTreeProps) {
  const { laid, svgW, svgH } = React.useMemo(() => buildLayout(nodes, edges), [nodes, edges]);
  const sym = React.useMemo(() => buildSymbolicMap(nodes, edges), [nodes, edges]);

  const nodeMap = React.useMemo(() => {
    const m = new Map<string, LayoutNode>();
    for (const n of laid) m.set(n.id, n);
    return m;
  }, [laid]);

  // Stable player → color mapping
  const colorPalette = React.useMemo(() => {
    const m = new Map<string, string>();
    let i = 0;
    for (const n of nodes) {
      if (n.player && !m.has(n.player)) m.set(n.player, PALETTE[i++ % PALETTE.length]);
    }
    return m;
  }, [nodes]);

  const [tip, setTip] = React.useState<TipState | null>(null);

  // ── Zoom & pan state ──
  const [zoom, setZoom] = React.useState(1);
  const [pan, setPan] = React.useState({ x: 0, y: 0 });
  const isPanning = React.useRef(false);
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
    isPanning.current = true;
    panStart.current = { x: e.clientX, y: e.clientY, panX: pan.x, panY: pan.y };
    (e.target as HTMLElement).setPointerCapture?.(e.pointerId);
  }
  function handlePointerMove(e: React.PointerEvent) {
    if (!isPanning.current) return;
    const dx = e.clientX - panStart.current.x;
    const dy = e.clientY - panStart.current.y;
    setPan({ x: panStart.current.panX + dx, y: panStart.current.panY + dy });
  }
  function handlePointerUp() {
    isPanning.current = false;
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
      <Legend items={sym.legend} printMode={printMode} />
      <p className="text-[10px] text-primary/80 mb-2" role="note">
        Highlighted path = recommended strategy
      </p>

      {/* Zoom controls */}
      {needsZoom && (
        <div className="flex items-center gap-1.5 mb-2">
          <button
            onClick={handleZoomOut}
            className="w-7 h-7 flex items-center justify-center rounded-md border border-zinc-700 bg-zinc-800/60 text-zinc-300 hover:bg-zinc-700 hover:text-zinc-100 transition-colors text-sm font-mono"
            title="Zoom out"
            aria-label="Zoom out"
          >
            &minus;
          </button>
          <button
            onClick={handleZoomReset}
            className="h-7 px-2 flex items-center justify-center rounded-md border border-zinc-700 bg-zinc-800/60 text-zinc-400 hover:bg-zinc-700 hover:text-zinc-100 transition-colors text-[10px] font-mono"
            title="Reset zoom"
            aria-label="Reset zoom"
          >
            {zoomPct}%
          </button>
          <button
            onClick={handleZoomIn}
            className="w-7 h-7 flex items-center justify-center rounded-md border border-zinc-700 bg-zinc-800/60 text-zinc-300 hover:bg-zinc-700 hover:text-zinc-100 transition-colors text-sm font-mono"
            title="Zoom in"
            aria-label="Zoom in"
          >
            +
          </button>
          <span className="text-[10px] text-zinc-500 ml-1.5">Scroll to zoom &middot; Drag to pan</span>
        </div>
      )}

      <div
        ref={containerRef}
        className="overflow-hidden rounded-lg"
        style={{ cursor: isPanning.current ? "grabbing" : needsZoom ? "grab" : "default" }}
        onMouseLeave={() => { setTip(null); isPanning.current = false; }}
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
            transition: isPanning.current ? "none" : "transform 0.15s ease-out",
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
            const code = sym.edgeCode(e);
            const rawColor = code.startsWith("S") ? "#3b82f6" : "#22c55e";
            const codeColor = isEq ? "#60a5fa" : rawColor;
            const strokeColor = isEq ? "#3b82f6" : "#3f3f46";

            const x1 = from.x, y1 = from.y + NODE_H / 2;
            const x2 = to.x,   y2 = to.y - NODE_H / 2;

            // Code pill at 38%, belief dot at 68%
            const ax = x1 + (x2 - x1) * 0.38, ay = y1 + (y2 - y1) * 0.38;
            const bx = x1 + (x2 - x1) * 0.68, by = y1 + (y2 - y1) * 0.68;

            const hasBelief = e.belief_label != null;
            const prob = e.belief_probability ?? 0.5;
            const dotColor = prob >= 0.7 ? "#22c55e" : prob >= 0.4 ? "#eab308" : "#ef4444";

            function onEdgeEnter(ev: React.MouseEvent | React.TouchEvent) {
              const { vx, vy } = vpos(ev);
              const fromNode = nodeMap.get(e.from);
              const toNode   = nodeMap.get(e.to);
              const fromLabel = fromNode?.player ?? fromNode?.label ?? "?";
              const toLabel   = toNode?.is_terminal
                ? sym.terminalCode(e.to)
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
                  strokeDasharray={isEq ? undefined : "5 3"}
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
                <CodePill x={ax} y={ay} code={code} fill={codeColor} weight={isEq ? 700 : 500} />

                {/* Probability (non-signaling) */}
                {e.probability != null && !hasBelief && (
                  <CodePill
                    x={bx} y={by}
                    code={`${Math.round(e.probability * 100)}%`}
                    fill="#52525b"
                    weight={400}
                  />
                )}

                {/* Belief dot (signaling games) */}
                {hasBelief && (
                  <g style={{ cursor: "default" }}>
                    <circle cx={bx} cy={by} r={5} fill={dotColor} opacity={0.88} />
                    <circle cx={bx} cy={by} r={5} fill="none" stroke={dotColor} strokeWidth={1.2} opacity={0.35} />
                    {/* Larger invisible hit area */}
                    <circle
                      cx={bx} cy={by} r={11} fill="transparent"
                      onMouseEnter={onBeliefEnter}
                      onTouchStart={onBeliefEnter}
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
            const color  = colorPalette.get(n.player ?? "") ?? "#71717a";
            const halfW  = n.nw / 2;
            const halfH  = NODE_H / 2;
            const tcode  = isTerm ? sym.terminalCode(n.id) : null;

            function onNodeEnter(ev: React.MouseEvent | React.TouchEvent) {
              const { vx, vy } = vpos(ev);
              if (isTerm) {
                const entries = Object.entries(n.payoffs ?? {});
                const lines: string[] = [];
                lines.push(`Outcome: ${n.label ?? "Terminal"}`);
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
                  code: tcode!,
                  codeColor: isEq ? "#60a5fa" : "#71717a",
                  title: `Terminal node ${tcode}`,
                  lines,
                  isEq,
                });
              } else {
                // Find outgoing edge actions for this decision node
                const outActions = edges
                  .filter((e) => e.from === n.id)
                  .map((e) => sym.edgeCode(e));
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
                    fill={isEq ? "rgba(59,130,246,0.14)" : "rgba(28,28,32,0.92)"}
                    stroke={isEq ? "#3b82f6" : "#3f3f46"}
                    strokeWidth={isEq ? 2 : 1}
                  />
                ) : (
                  <ellipse
                    cx={n.x} cy={n.y}
                    rx={halfW} ry={halfH}
                    fill={isEq ? "rgba(59,130,246,0.12)" : "rgba(28,28,32,0.92)"}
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
                      fill="#71717a"
                    >
                      {trunc(n.label ?? "", 16)}
                    </text>
                  </>
                )}

                {/* Terminal node — symbolic T-code */}
                {isTerm && (
                  <text
                    x={n.x} y={n.y + 5}
                    textAnchor="middle"
                    fontSize={12} fontWeight={700}
                    fontFamily="ui-monospace, monospace"
                    fill={isEq ? "#60a5fa" : "#71717a"}
                  >
                    {tcode}
                  </text>
                )}

                {/* Payoffs below terminal */}
                {isTerm && n.payoffs && Object.keys(n.payoffs).length > 0 && (
                  <text
                    x={n.x} y={n.y + halfH + 13}
                    textAnchor="middle"
                    fontSize={8.5}
                    fill={isEq ? "#60a5fa" : "#71717a"}
                    fontWeight={isEq ? 600 : 400}
                  >
                    ({Object.values(n.payoffs).map((v) => formatDisplayNumber(v)).join(", ")})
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
        <p className="text-[10px] text-zinc-500 mt-1.5 text-center">
          Viewing at {zoomPct}% &mdash; click the percentage to reset
        </p>
      )}
    </Wrapper>
  );
}
