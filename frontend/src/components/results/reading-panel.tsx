"use client";

import * as React from "react";
import { GlassCard } from "@/components/ui/glass-card";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { ChevronDown, ClipboardCheck, RotateCcw } from "lucide-react";
import type { Reading, ReadingEntry } from "@/types/analysis";
import { possessive } from "@/lib/player-names";

interface ReadingPanelProps {
  reading: Reading;
  /** Re-solve with corrected values (ids from reading.entries). */
  onCorrect: (values: Record<string, number>) => void;
  isCorrecting: boolean;
  /** The numbers shown were already corrected by the user. */
  edited?: boolean;
  className?: string;
}

type Draft = Record<string, string>;

function toDraft(entries: ReadingEntry[]): Draft {
  return Object.fromEntries(entries.map((e) => [e.id, String(e.value)]));
}

/** Parse a typed number; accepts "1,200", "$40", "-4", "1.5". */
export function parseDraftNumber(text: string): number | null {
  const cleaned = text.replace(/[$€£,\s]/g, "");
  if (cleaned === "" || cleaned === "-" || cleaned === ".") return null;
  const n = Number(cleaned);
  return Number.isFinite(n) ? n : null;
}

/** What the header claims about the numbers. It never says "from your text" about an inferred one. */
export function readingSummary(entries: ReadingEntry[]): string {
  const inferred = entries.filter((e) => e.source === "inferred").length;
  const written = entries.length - inferred;
  if (inferred === 0) return `${written} numbers taken from your text`;
  if (written === 0) return `${inferred} numbers inferred from your description`;
  return `${written} numbers taken from your text, ${inferred} inferred`;
}

function NumberCell({
  id,
  value,
  original,
  onChange,
  label,
  disabled,
}: {
  id: string;
  value: string;
  original: number;
  onChange: (id: string, value: string) => void;
  label: string;
  disabled: boolean;
}) {
  const parsed = parseDraftNumber(value);
  const changed = parsed !== null && parsed !== original;
  return (
    <input
      aria-label={label}
      inputMode="decimal"
      value={value}
      disabled={disabled}
      onChange={(e) => onChange(id, e.target.value)}
      className={cn(
        "w-20 rounded-md border bg-transparent px-2 py-1 text-center text-sm tabular-nums",
        "focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
        parsed === null ? "border-red-500/60" : changed ? "border-amber-400/70 text-amber-200" : "border-zinc-700/60"
      )}
    />
  );
}

/**
 * "Check our reading": every number the AI took from the scenario. A misread value can be
 * corrected here; the game is then re-solved and re-checked without another AI call.
 */
export function ReadingPanel({ reading, onCorrect, isCorrecting, edited, className }: ReadingPanelProps) {
  const [open, setOpen] = React.useState(false);
  const [draft, setDraft] = React.useState<Draft>(() => toDraft(reading.entries));
  React.useEffect(() => setDraft(toDraft(reading.entries)), [reading]);

  const byId = React.useMemo(
    () => Object.fromEntries(reading.entries.map((e) => [e.id, e])),
    [reading.entries]
  );
  const setValue = (id: string, value: string) => setDraft((d) => ({ ...d, [id]: value }));

  const changes: Record<string, number> = {};
  let invalid = false;
  for (const e of reading.entries) {
    const n = parseDraftNumber(draft[e.id] ?? "");
    if (n === null) invalid = true;
    else if (n !== e.value) changes[e.id] = n;
  }
  const changeCount = Object.keys(changes).length;

  const matrix = reading.matrix;
  const inMatrix = new Set(matrix ? matrix.cells.flat().flatMap((c) => [c.p1, c.p2]) : []);
  const listed = reading.entries.filter((e) => !inMatrix.has(e.id));
  const groups = listed.reduce<Record<string, ReadingEntry[]>>((acc, e) => {
    (acc[e.group] ??= []).push(e);
    return acc;
  }, {});

  return (
    <GlassCard className={cn("p-0 overflow-hidden", className)}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex w-full items-center justify-between gap-3 px-5 py-4 text-left hover:bg-zinc-800/30 transition-colors"
      >
        <span className="flex items-center gap-2">
          <ClipboardCheck className="h-4 w-4 text-primary" />
          <span className="font-medium text-foreground">Check our reading</span>
          <span className="text-xs text-foreground-muted">
            {edited ? "Numbers corrected by you" : readingSummary(reading.entries)}
          </span>
        </span>
        <ChevronDown className={cn("h-4 w-4 text-foreground-muted transition-transform", open && "rotate-180")} />
      </button>

      {open && (
        <div className="space-y-5 border-t border-zinc-800/60 px-5 py-4">
          <p className="text-sm text-foreground-muted">
            The answer is computed from these numbers.
            {reading.entries.some((e) => e.source === "inferred") &&
              " The ones marked inferred are not written in your text. They were worked out or chosen from your description, so check those first."}{" "}
            If one doesn&apos;t match your situation, change it
            and re-solve. This is instant and doesn&apos;t use the AI again.
          </p>

          {matrix && (
            <div className="overflow-x-auto">
              <table className="text-sm">
                <caption className="pb-2 text-left text-xs text-foreground-muted">
                  Each cell: {possessive(matrix.row_player)} payoff, then {possessive(matrix.col_player, false)} payoff
                </caption>
                <thead>
                  <tr>
                    <th className="px-2 py-1 text-left text-xs font-normal text-foreground-muted">
                      {matrix.row_player} ↓ / {matrix.col_player} →
                    </th>
                    {matrix.cols.map((c) => (
                      <th key={c} className="px-2 py-1 text-center text-xs font-medium text-amber-300/90">{c}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {matrix.rows.map((r, i) => (
                    <tr key={r}>
                      <th className="px-2 py-1 text-left text-xs font-medium text-blue-300/90">{r}</th>
                      {matrix.cells[i].map((cell, j) => (
                        <td key={j} className="px-2 py-1">
                          <div className="flex items-center gap-1">
                            <NumberCell
                              id={cell.p1}
                              value={draft[cell.p1] ?? ""}
                              original={byId[cell.p1]?.value ?? 0}
                              onChange={setValue}
                              disabled={isCorrecting}
                              label={`${possessive(matrix.row_player)} payoff for ${r} and ${matrix.cols[j]}`}
                            />
                            <span className="text-foreground-muted">,</span>
                            <NumberCell
                              id={cell.p2}
                              value={draft[cell.p2] ?? ""}
                              original={byId[cell.p2]?.value ?? 0}
                              onChange={setValue}
                              disabled={isCorrecting}
                              label={`${possessive(matrix.col_player)} payoff for ${r} and ${matrix.cols[j]}`}
                            />
                          </div>
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {Object.entries(groups).map(([group, entries]) => (
            <div key={group} className="space-y-2">
              <h4 className="text-xs font-medium uppercase tracking-wide text-foreground-muted">{group}</h4>
              <ul className="space-y-1.5">
                {entries.map((e) => (
                  <li key={e.id} className="flex items-center justify-between gap-3">
                    <span className="text-sm text-foreground">
                      {e.label}
                      {e.source === "inferred" && <span className="ml-2 text-xs text-amber-300">inferred</span>}
                    </span>
                    <NumberCell
                      id={e.id}
                      value={draft[e.id] ?? ""}
                      original={e.value}
                      onChange={setValue}
                      disabled={isCorrecting}
                      label={e.label}
                    />
                  </li>
                ))}
              </ul>
            </div>
          ))}

          <div className="flex flex-wrap items-center gap-3">
            <Button
              size="sm"
              disabled={changeCount === 0 || invalid || isCorrecting}
              onClick={() => onCorrect(changes)}
            >
              {isCorrecting ? "Re-solving…" : changeCount ? `Re-solve with ${changeCount} change${changeCount === 1 ? "" : "s"}` : "Re-solve"}
            </Button>
            {changeCount > 0 && !isCorrecting && (
              <Button size="sm" variant="ghost" onClick={() => setDraft(toDraft(reading.entries))}>
                <RotateCcw className="mr-1 h-3.5 w-3.5" /> Undo changes
              </Button>
            )}
            {invalid && <span className="text-xs text-red-400">Enter a number in every box.</span>}
            {!invalid && changeCount === 0 && (
              <span className="text-xs text-foreground-muted">Edit any number to re-solve.</span>
            )}
          </div>
        </div>
      )}
    </GlassCard>
  );
}
