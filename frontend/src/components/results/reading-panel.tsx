"use client";

import * as React from "react";
import { GlassCard } from "@/components/ui/glass-card";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { ChevronDown, ClipboardCheck, RotateCcw } from "lucide-react";
import { PlayerToken } from "@/components/visualization/payoff-board";
import type { Reading, ReadingEntry } from "@/types/analysis";
import { possessive } from "@/lib/player-names";

interface ReadingPanelProps {
  reading: Reading;
  /** Re-solve with corrected values (ids from reading.entries). Without it the numbers are read-only. */
  onCorrect?: (values: Record<string, number>) => void;
  isCorrecting?: boolean;
  /** The numbers shown were already corrected by the user. */
  edited?: boolean;
  className?: string;
}

type Draft = Record<string, string>;

function toDraft(entries: ReadingEntry[]): Draft {
  return Object.fromEntries(entries.map((e) => [e.id, e.value === null ? "" : String(e.value)]));
}

/** Parse a typed number; accepts "1,200", "$40", "-4", "1.5". */
export function parseDraftNumber(text: string): number | null {
  const cleaned = text.replace(/[$€£,\s]/g, "");
  if (cleaned === "" || cleaned === "-" || cleaned === ".") return null;
  const n = Number(cleaned);
  return Number.isFinite(n) ? n : null;
}

/** A missing number that is still an empty box. */
const isUnfilled = (text: string, original: number | null) => original === null && text.trim() === "";

const countNumbers = (n: number) => `${n} number${n === 1 ? "" : "s"}`;

/** What the header claims about the numbers. It says "from your text" only about numbers recorded as such. */
export function readingSummary(entries: ReadingEntry[]): string {
  const count = (source: ReadingEntry["source"]) => entries.filter((e) => e.source === source).length;
  const text = count("text");
  const inferred = count("inferred");
  const changed = count("changed");
  const missing = count("missing");
  if (text + inferred + changed + missing < entries.length) return `${countNumbers(entries.length)} used for the answer`;
  const parts: string[] = [];
  if (text > 0) parts.push(`${countNumbers(text)} taken from your text`);
  if (inferred > 0) parts.push(text > 0 ? `${inferred} inferred` : `${countNumbers(inferred)} inferred from your description`);
  if (changed > 0) parts.push(parts.length > 0 ? `${changed} changed by you` : `${countNumbers(changed)} changed by you`);
  if (missing > 0) parts.push(parts.length > 0 ? `${missing} missing` : `${countNumbers(missing)} missing`);
  return parts.join(", ");
}

const SOURCE_NOTES: Record<string, string> = { inferred: "inferred", changed: "changed by you", missing: "missing" };

function NumberCell({
  id,
  value,
  original,
  onChange,
  label,
  source,
  disabled,
  readOnly,
}: {
  id: string;
  value: string;
  original: number | null;
  onChange: (id: string, value: string) => void;
  label: string;
  source: ReadingEntry["source"];
  disabled: boolean;
  readOnly: boolean;
}) {
  const noteId = React.useId();
  const parsed = parseDraftNumber(value);
  const changed = parsed !== null && parsed !== original;
  const invalid = parsed === null && !isUnfilled(value, original);
  const note = source ? SOURCE_NOTES[source] : undefined;
  return (
    <span className="inline-flex flex-col items-center gap-0.5">
      <input
        aria-label={label}
        aria-describedby={note ? noteId : undefined}
        aria-invalid={invalid}
        inputMode="decimal"
        value={value}
        disabled={disabled}
        readOnly={readOnly}
        onChange={(e) => onChange(id, e.target.value)}
        className={cn(
          "w-24 rounded-md border bg-background px-1 py-1 text-center font-mono text-sm tabular-nums max-sm:[td_&]:w-16",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          (source === "inferred" || source === "missing") && "border-dashed",
          invalid ? "border-destructive" : changed ? "border-warning/70 text-warning" : "border-line-strong"
        )}
      />
      {note && (
        <span id={noteId} className="whitespace-nowrap text-xs text-foreground-muted">
          {note}
        </span>
      )}
    </span>
  );
}

/**
 * "Check our reading": every number the AI took from the scenario. A misread value can be
 * corrected here; the game is then re-solved and re-checked without another AI call.
 */
export function ReadingPanel({ reading, onCorrect, isCorrecting = false, edited, className }: ReadingPanelProps) {
  const missingCount = reading.entries.filter((e) => e.source === "missing").length;
  const [open, setOpen] = React.useState(missingCount > 0);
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
    if (n === null) invalid ||= !isUnfilled(draft[e.id] ?? "", e.value);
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
        className="flex w-full items-center justify-between gap-3 rounded-2xl px-5 py-4 text-left hover:bg-background-elevated transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
      >
        <span className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
          <ClipboardCheck className="h-4 w-4 text-foreground-muted" aria-hidden />
          <span className="font-medium text-foreground">Check our reading</span>
          <span className="text-sm text-foreground-muted">
            {edited ? "Numbers corrected by you" : readingSummary(reading.entries)}
          </span>
        </span>
        <ChevronDown aria-hidden className={cn("h-4 w-4 shrink-0 text-foreground-muted transition-transform", open && "rotate-180")} />
      </button>

      {open && (
        <div className="space-y-5 border-t border-line px-5 py-4">
          <p className="text-sm text-foreground-muted">
            {missingCount === 0
              ? "The answer is computed from these numbers."
              : `Your text does not give ${missingCount === 1 ? "one number" : `${missingCount} numbers`} needed for an exact answer, so the answer above is an AI estimate. Fill in the empty ${missingCount === 1 ? "box" : "boxes"} and re-solve to replace it with a calculated one.`}
            {reading.entries.some((e) => e.source === "inferred") &&
              " The ones marked inferred are not written in your text. They were worked out or chosen from your description, so check those first."}{" "}
            {onCorrect &&
              "If one doesn't match your situation, change it and re-solve. This is instant and doesn't use the AI again."}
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
                      <th key={c} className="px-2 py-1 text-center text-xs font-medium text-player-b">
                        <PlayerToken player="b" />
                        {c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {matrix.rows.map((r, i) => (
                    <tr key={r}>
                      <th className="px-2 py-1 text-left text-xs font-medium text-player-a">
                        <PlayerToken player="a" />
                        {r}
                      </th>
                      {matrix.cells[i].map((cell, j) => (
                        <td key={j} className="px-2 py-1">
                          <div className="flex items-start gap-1">
                            <NumberCell
                              id={cell.p1}
                              value={draft[cell.p1] ?? ""}
                              original={byId[cell.p1]?.value ?? null}
                              source={byId[cell.p1]?.source}
                              onChange={setValue}
                              disabled={isCorrecting}
                              readOnly={!onCorrect}
                              label={`${possessive(matrix.row_player)} payoff for ${r} and ${matrix.cols[j]}`}
                            />
                            <span className="pt-1 text-foreground-muted">,</span>
                            <NumberCell
                              id={cell.p2}
                              value={draft[cell.p2] ?? ""}
                              original={byId[cell.p2]?.value ?? null}
                              source={byId[cell.p2]?.source}
                              onChange={setValue}
                              disabled={isCorrecting}
                              readOnly={!onCorrect}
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
              <h4 className="text-sm font-semibold text-foreground">{group}</h4>
              <ul className="space-y-1.5">
                {entries.map((e) => (
                  <li key={e.id} className="flex items-center justify-between gap-3">
                    <span className="text-sm text-foreground">{e.label}</span>
                    <NumberCell
                      id={e.id}
                      value={draft[e.id] ?? ""}
                      original={e.value}
                      source={e.source}
                      onChange={setValue}
                      disabled={isCorrecting}
                      readOnly={!onCorrect}
                      label={e.label}
                    />
                  </li>
                ))}
              </ul>
            </div>
          ))}

          {onCorrect && (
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
              {invalid && <span className="text-xs text-destructive">Enter a number in every box.</span>}
              {!invalid && changeCount === 0 && (
                <span className="text-xs text-foreground-muted">
                  {missingCount > 0 ? "Fill in the missing numbers to re-solve." : "Edit any number to re-solve."}
                </span>
              )}
            </div>
          )}
        </div>
      )}
    </GlassCard>
  );
}
