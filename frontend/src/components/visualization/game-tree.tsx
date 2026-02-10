"use client";

import * as React from "react";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import type { GameTreeNode, GameTreeEdge } from "@/types/analysis";

interface GameTreeProps {
  nodes: GameTreeNode[];
  edges: GameTreeEdge[];
  className?: string;
}

// Layout constants
const NODE_W = 110;
const NODE_H = 56;
const LEVEL_GAP_Y = 100;
const MIN_GAP_X = 140;

interface LayoutNode extends GameTreeNode {
  x: number;
  y: number;
  depth: number;
}

function buildLayout(
  nodes: GameTreeNode[],
  edges: GameTreeEdge[]
): { laid: LayoutNode[]; width: number; height: number } {
  if (nodes.length === 0) return { laid: [], width: 0, height: 0 };

  const childMap = new Map<string, string[]>();
  const parentSet = new Set<string>();
  for (const e of edges) {
    if (!childMap.has(e.from)) childMap.set(e.from, []);
    childMap.get(e.from)!.push(e.to);
    parentSet.add(e.to);
  }

  const roots = nodes.filter((n) => !parentSet.has(n.id));
  const root = roots[0] ?? nodes[0];

  // BFS to assign depths
  const depthMap = new Map<string, number>();
  const queue: string[] = [root.id];
  depthMap.set(root.id, 0);
  while (queue.length > 0) {
    const cur = queue.shift()!;
    const children = childMap.get(cur) ?? [];
    for (const c of children) {
      if (!depthMap.has(c)) {
        depthMap.set(c, depthMap.get(cur)! + 1);
        queue.push(c);
      }
    }
  }

  // Group by depth
  const levels = new Map<number, GameTreeNode[]>();
  let maxDepth = 0;
  for (const n of nodes) {
    const d = depthMap.get(n.id) ?? 0;
    maxDepth = Math.max(maxDepth, d);
    if (!levels.has(d)) levels.set(d, []);
    levels.get(d)!.push(n);
  }

  // Assign x positions per level
  let maxWidth = 0;
  const laid: LayoutNode[] = [];
  for (let d = 0; d <= maxDepth; d++) {
    const lvl = levels.get(d) ?? [];
    const totalW = lvl.length * MIN_GAP_X;
    maxWidth = Math.max(maxWidth, totalW);
  }

  for (let d = 0; d <= maxDepth; d++) {
    const lvl = levels.get(d) ?? [];
    const startX = (maxWidth - lvl.length * MIN_GAP_X) / 2;
    for (let i = 0; i < lvl.length; i++) {
      laid.push({
        ...lvl[i],
        x: startX + i * MIN_GAP_X + MIN_GAP_X / 2,
        y: d * LEVEL_GAP_Y + NODE_H,
        depth: d,
      });
    }
  }

  return {
    laid,
    width: Math.max(maxWidth, MIN_GAP_X) + NODE_W,
    height: (maxDepth + 1) * LEVEL_GAP_Y + NODE_H * 2,
  };
}

const PLAYER_COLORS: Record<string, string> = {
  "Player 1": "#3b82f6",
  "Player 2": "#22c55e",
  "Player 3": "#f59e0b",
  Nature: "#a855f7",
};

function getPlayerColor(player?: string): string {
  if (!player) return "#71717a";
  return PLAYER_COLORS[player] ?? "#71717a";
}

export function GameTree({ nodes, edges, className }: GameTreeProps) {
  const { laid, width, height } = React.useMemo(
    () => buildLayout(nodes, edges),
    [nodes, edges]
  );

  const nodeMap = React.useMemo(() => {
    const m = new Map<string, LayoutNode>();
    for (const n of laid) m.set(n.id, n);
    return m;
  }, [laid]);

  if (laid.length === 0) {
    return (
      <GlassCard className={cn("p-8 text-center text-sm text-foreground-muted", className)}>
        No game tree data available.
      </GlassCard>
    );
  }

  const svgW = Math.max(width, 300);
  const svgH = Math.max(height, 200);

  return (
    <GlassCard className={cn("p-4 overflow-x-auto", className)}>
      <svg
        viewBox={`0 0 ${svgW} ${svgH}`}
        className="w-full"
        style={{ minWidth: 300, maxHeight: 500 }}
        role="img"
        aria-label="Game tree showing sequential decisions and equilibrium path"
      >
        {/* Edges */}
        {edges.map((e, i) => {
          const from = nodeMap.get(e.from);
          const to = nodeMap.get(e.to);
          if (!from || !to) return null;
          const isEq = e.is_equilibrium_path;
          const midY = (from.y + NODE_H / 2 + to.y - NODE_H / 2) / 2;
          const offsetX = (from.x + to.x) / 2 + (to.x > from.x ? 8 : -8);
          const hasBelief = e.belief_label != null;
          const prob = e.belief_probability ?? 0.5;
          const beliefColor = hasBelief
            ? prob >= 0.7
              ? "#22c55e"
              : prob >= 0.4
                ? "#eab308"
                : "#ef4444"
            : "#71717a";
          return (
            <g key={`e-${i}`}>
              <line
                x1={from.x}
                y1={from.y + NODE_H / 2}
                x2={to.x}
                y2={to.y - NODE_H / 2}
                stroke={isEq ? "#3b82f6" : "#52525b"}
                strokeWidth={isEq ? 2.5 : 1.5}
                strokeDasharray={isEq ? undefined : "4 2"}
              />
              {/* Action label on edge */}
              <text
                x={offsetX}
                y={midY}
                textAnchor="middle"
                className="text-[10px]"
                fill={isEq ? "#60a5fa" : "#a1a1aa"}
                fontWeight={isEq ? 600 : 400}
              >
                {e.action}
              </text>
              {e.probability != null && !hasBelief && (
                <text
                  x={offsetX}
                  y={midY + 12}
                  textAnchor="middle"
                  className="text-[9px]"
                  fill="#71717a"
                >
                  p={e.probability}
                </text>
              )}
              {hasBelief && (
                <g>
                  <title>
                    {`After seeing ${e.action}, receiver belief: ${e.belief_label ?? ""}. ${Math.round((e.belief_probability ?? 0.5) * 100)}% confidence.`}
                  </title>
                  <text
                    x={offsetX}
                    y={midY + 12}
                    textAnchor="middle"
                    className="text-[9px]"
                    fill={beliefColor}
                  >
                    {e.belief_label}
                  </text>
                </g>
              )}
            </g>
          );
        })}

        {/* Nodes */}
        {laid.map((n) => {
          const isTerminal = n.is_terminal;
          const isEqPath = n.is_equilibrium_path;
          const color = getPlayerColor(n.player);
          const halfW = NODE_W / 2;
          const halfH = NODE_H / 2;

          return (
            <g key={n.id}>
              {isTerminal ? (
                <rect
                  x={n.x - halfW}
                  y={n.y - halfH}
                  width={NODE_W}
                  height={NODE_H}
                  rx={8}
                  fill={isEqPath ? "rgba(59,130,246,0.15)" : "rgba(39,39,42,0.8)"}
                  stroke={isEqPath ? "#3b82f6" : "#52525b"}
                  strokeWidth={isEqPath ? 2 : 1}
                />
              ) : (
                <ellipse
                  cx={n.x}
                  cy={n.y}
                  rx={halfW}
                  ry={halfH}
                  fill={isEqPath ? "rgba(59,130,246,0.12)" : "rgba(39,39,42,0.8)"}
                  stroke={color}
                  strokeWidth={isEqPath ? 2 : 1.5}
                />
              )}
              {/* Player label */}
              {n.player && (
                <text
                  x={n.x}
                  y={n.y - 6}
                  textAnchor="middle"
                  className="text-[10px] font-medium"
                  fill={color}
                >
                  {n.player}
                </text>
              )}
              {/* Node label */}
              <text
                x={n.x}
                y={n.y + (n.player ? 8 : 2)}
                textAnchor="middle"
                className="text-[10px]"
                fill="#e4e4e7"
              >
                {n.label}
              </text>
              {/* Terminal payoffs */}
              {isTerminal && n.payoffs && (
                <text
                  x={n.x}
                  y={n.y + halfH + 14}
                  textAnchor="middle"
                  className="text-[9px]"
                  fill={isEqPath ? "#60a5fa" : "#a1a1aa"}
                  fontWeight={isEqPath ? 600 : 400}
                >
                  ({Object.values(n.payoffs).join(", ")})
                </text>
              )}
            </g>
          );
        })}
      </svg>
    </GlassCard>
  );
}
