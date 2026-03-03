"use client";

import * as React from "react";
import { GlassCard } from "@/components/ui/glass-card";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { normalizeDisplayText } from "@/lib/normalize-display-text";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  ChevronDown,
  ChevronRight,
  Copy,
  Check,
  FileText,
  Target,
  Users,
  TrendingUp,
  Lightbulb,
  AlertTriangle,
  ListChecks,
  ChevronsDown,
  ChevronsUp,
} from "lucide-react";

/* ------------------------------------------------------------------ */
/*  Game theory terminology glossary                                    */
/* ------------------------------------------------------------------ */

const GLOSSARY: Record<string, string> = {
  "Nash equilibrium": "A stable outcome where no player can improve their payoff by changing strategy alone.",
  "equilibrium": "A stable outcome where no player benefits from unilaterally changing strategy.",
  "dominated strategy": "A strategy that always produces a worse outcome than another, regardless of what opponents do.",
  "dominant strategy": "A strategy that always produces the best outcome regardless of what opponents do.",
  "Pareto efficient": "An outcome where no player can be made better off without making another worse off.",
  "Pareto optimal": "An outcome where no player can be made better off without making another worse off.",
  "BATNA": "Best Alternative To Negotiated Agreement — the fallback if negotiations fail.",
  "mixed strategy": "Randomizing between actions with specific probabilities rather than choosing one action deterministically.",
  "Shapley value": "A fair division method that allocates payoffs based on each player's marginal contribution.",
  "subgame perfect": "A strategy that remains optimal at every decision point, not just the start of the game.",
  "zero-sum": "A situation where one player's gain is exactly another's loss — total payoffs always sum to zero.",
  "minimax": "A strategy that minimizes the maximum possible loss — playing it safe against worst-case scenarios.",
};

// Build regex from glossary keys (longest first to avoid partial matches)
const GLOSSARY_PATTERN = new RegExp(
  `(${Object.keys(GLOSSARY).sort((a, b) => b.length - a.length).map(k => k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join("|")})`,
  "gi"
);

/* ------------------------------------------------------------------ */
/*  Lightweight markdown renderer                                      */
/* ------------------------------------------------------------------ */

function renderMarkdown(text: string | null | undefined): React.ReactNode {
  const s = text == null ? "" : String(text);
  if (!s.trim()) return null;
  const lines = s.split("\n");
  const out: React.ReactNode[] = [];
  let key = 0;
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (line.startsWith("### ")) {
      out.push(
        <h4
          key={key++}
          className="text-xs font-semibold text-foreground-muted mt-3 mb-1 uppercase tracking-wider"
        >
          {line.slice(4)}
        </h4>
      );
    } else if (line.startsWith("- ") || line.startsWith("* ")) {
      const bulletContent = line.startsWith("- ") ? line.slice(2) : line.slice(2);
      out.push(
        <li key={key++} className="text-sm text-foreground-muted leading-relaxed ml-4 list-disc">
          {renderInline(bulletContent)}
        </li>
      );
    } else if (line.trim()) {
      out.push(
        <p key={key++} className="text-sm text-foreground-muted leading-relaxed mb-2 last:mb-0">
          {renderInline(line)}
        </p>
      );
    } else {
      out.push(<div key={key++} className="h-2" />);
    }
  }
  return <>{out}</>;
}

/** Track which terms have already been annotated to only annotate first occurrence */
const annotatedTermsRef = { current: new Set<string>() };

/** Render a single text segment, annotating glossary terms with tooltips */
function renderWithGlossary(text: string, baseKey: number): React.ReactNode {
  const parts = text.split(GLOSSARY_PATTERN);
  if (parts.length <= 1) return text;

  return parts.map((part, idx) => {
    const lowerPart = part.toLowerCase();
    const matchedKey = Object.keys(GLOSSARY).find(k => k.toLowerCase() === lowerPart);
    if (matchedKey && !annotatedTermsRef.current.has(matchedKey.toLowerCase())) {
      annotatedTermsRef.current.add(matchedKey.toLowerCase());
      return (
        <TooltipProvider key={`${baseKey}-gl-${idx}`}>
          <Tooltip>
            <TooltipTrigger asChild>
              <span className="underline decoration-dotted decoration-primary/40 underline-offset-2 cursor-help text-foreground">
                {part}
              </span>
            </TooltipTrigger>
            <TooltipContent side="top" className="max-w-xs">
              <p className="text-xs">{GLOSSARY[matchedKey]}</p>
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>
      );
    }
    return <React.Fragment key={`${baseKey}-gl-${idx}`}>{part}</React.Fragment>;
  });
}

/** Render inline bold markers and glossary terms */
function renderInline(text: string): React.ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((p, j) =>
    p.startsWith("**") && p.endsWith("**") ? (
      <strong key={j} className="font-medium text-foreground">
        {renderWithGlossary(p.slice(2, -2), j * 1000)}
      </strong>
    ) : (
      <React.Fragment key={j}>{renderWithGlossary(p, j * 1000)}</React.Fragment>
    )
  );
}

/* ------------------------------------------------------------------ */
/*  Section component                                                  */
/* ------------------------------------------------------------------ */

interface SectionConfig {
  key: string;
  title: string;
  icon: React.ElementType;
  accentColor: string; // Tailwind color classes for the icon badge
}

const SECTIONS: SectionConfig[] = [
  { key: "summary", title: "Situation Summary", icon: FileText, accentColor: "bg-blue-500/10 text-blue-400" },
  { key: "action", title: "Recommended Action", icon: Target, accentColor: "bg-emerald-500/10 text-emerald-400" },
  { key: "opponent_perspective", title: "Opponent's Perspective", icon: Users, accentColor: "bg-amber-500/10 text-amber-400" },
  { key: "outcome", title: "Expected Outcome", icon: TrendingUp, accentColor: "bg-violet-500/10 text-violet-400" },
  { key: "insights", title: "Key Insights", icon: Lightbulb, accentColor: "bg-cyan-500/10 text-cyan-400" },
  { key: "caveats", title: "Caution", icon: AlertTriangle, accentColor: "bg-rose-500/10 text-rose-400" },
];

interface SectionProps {
  config: SectionConfig;
  content: string | undefined;
  open: boolean;
  onToggle: () => void;
}

const EMPTY_PLACEHOLDER = "This section has no content for this analysis.";

function Section({ config, content, open, onToggle }: SectionProps) {
  const [copied, setCopied] = React.useState(false);
  const Icon = config.icon;
  const hasContent = (content ?? "").trim().length > 0;
  const displayContent = hasContent ? normalizeDisplayText(content) : EMPTY_PLACEHOLDER;

  const handleCopy = async () => {
    if (!hasContent) return;
    await navigator.clipboard.writeText(normalizeDisplayText(content));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="border-b border-zinc-800/50 last:border-0">
      <div className="flex w-full items-center justify-between gap-2 py-3">
        <button
          type="button"
          onClick={onToggle}
          className="flex flex-1 items-center gap-3 text-left group cursor-pointer min-w-0 border-0 bg-transparent p-0 text-inherit"
          aria-expanded={open}
          aria-controls={`section-content-${config.key}`}
        >
          {open ? (
            <ChevronDown className="h-4 w-4 shrink-0 text-foreground-muted" />
          ) : (
            <ChevronRight className="h-4 w-4 shrink-0 text-foreground-muted" />
          )}
          <span className={cn("inline-flex items-center justify-center w-6 h-6 rounded-md shrink-0", config.accentColor)}>
            <Icon className="h-3.5 w-3.5" />
          </span>
          <span className="text-sm font-medium text-foreground group-hover:text-primary transition-colors">
            {config.title}
          </span>
        </button>
        {hasContent && (
          <Button
            variant="ghost"
            size="icon"
            className="h-8 w-8 shrink-0 opacity-0 group-hover:opacity-100 hover:opacity-100 focus:opacity-100 transition-opacity"
            onClick={(e) => {
              e.stopPropagation();
              handleCopy();
            }}
          >
            {copied ? (
              <Check className="h-4 w-4 text-success" />
            ) : (
              <Copy className="h-4 w-4" />
            )}
          </Button>
        )}
      </div>
      {open && (
        <div
          id={`section-content-${config.key}`}
          className={cn("pb-4 pl-[3.25rem] pr-10", !hasContent && "text-foreground-muted italic text-sm")}
        >
          {renderMarkdown(displayContent)}
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Main ExplanationPanel                                              */
/* ------------------------------------------------------------------ */

export interface ExplanationPanelProps {
  summary?: string;
  action?: string;
  opponent_perspective?: string;
  outcome?: string;
  insights?: string;
  caveats?: string;
  assumptions?: string[];
  className?: string;
  /** When true, all sections start expanded (e.g. for export preview). */
  defaultAllExpanded?: boolean;
}

export function ExplanationPanel({
  summary = "",
  action = "",
  opponent_perspective = "",
  outcome = "",
  insights = "",
  caveats = "",
  assumptions = [],
  className,
  defaultAllExpanded = false,
}: ExplanationPanelProps) {
  // Reset glossary term tracking on each render so first occurrence resets
  annotatedTermsRef.current = new Set<string>();

  const sectionData: Record<string, string> = {
    summary: summary ?? "",
    action: action ?? "",
    opponent_perspective: opponent_perspective ?? "",
    outcome: outcome ?? "",
    insights: insights ?? "",
    caveats: caveats ?? "",
  };

  // State for each section: all closed by default unless defaultAllExpanded
  const [openSections, setOpenSections] = React.useState<Record<string, boolean>>(() =>
    Object.fromEntries(SECTIONS.map((s) => [s.key, defaultAllExpanded]))
  );

  const allOpen = SECTIONS.every((s) => openSections[s.key]);

  const handleExpandAll = () => {
    setOpenSections(Object.fromEntries(SECTIONS.map((s) => [s.key, true])));
  };

  const handleCollapseAll = () => {
    setOpenSections(Object.fromEntries(SECTIONS.map((s) => [s.key, false])));
  };

  const handleToggle = (key: string) => {
    setOpenSections((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const safeAssumptions = assumptions ?? [];
  const [openAssumptions, setOpenAssumptions] = React.useState(false);
  // Always show all 6 sections so the explanation is clearly divided into 6 parts; use placeholder when empty
  const sectionsToShow = SECTIONS.map((config) => ({
    config,
    content: (sectionData[config.key] ?? "").trim() || undefined,
  }));

  return (
    <GlassCard className={cn("p-6", className)} aria-labelledby="section-explanation" enableHover={false}>
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-base font-semibold text-foreground">
          Details
        </h3>
        <Button
          variant="ghost"
          size="sm"
          onClick={allOpen ? handleCollapseAll : handleExpandAll}
          className="h-7 text-xs"
        >
          {allOpen ? (
            <>
              <ChevronsUp className="h-3 w-3 mr-1" />
              Collapse all
            </>
          ) : (
            <>
              <ChevronsDown className="h-3 w-3 mr-1" />
              Expand all
            </>
          )}
        </Button>
      </div>
      <div className="space-y-0">
        {sectionsToShow.map(({ config, content }) => (
          <Section
            key={config.key}
            config={config}
            content={content}
            open={openSections[config.key] ?? false}
            onToggle={() => handleToggle(config.key)}
          />
        ))}

        {safeAssumptions.length > 0 && (
          <div className="border-b border-zinc-800/50 last:border-0">
            <button
              type="button"
              onClick={() => setOpenAssumptions((o) => !o)}
              className="flex w-full items-center gap-3 py-3 text-left group cursor-pointer min-w-0 border-0 bg-transparent p-0 text-inherit"
              aria-expanded={openAssumptions}
            >
              {openAssumptions ? (
                <ChevronDown className="h-4 w-4 shrink-0 text-foreground-muted" />
              ) : (
                <ChevronRight className="h-4 w-4 shrink-0 text-foreground-muted" />
              )}
              <span className="inline-flex items-center justify-center w-6 h-6 rounded-md shrink-0 bg-zinc-500/10 text-zinc-400">
                <ListChecks className="h-3.5 w-3.5" />
              </span>
              <span className="text-sm font-medium text-foreground group-hover:text-primary transition-colors">
                Assumptions
              </span>
              <span className="text-xs text-foreground-muted">
                ({safeAssumptions.length})
              </span>
            </button>
            {openAssumptions && (
              <ul className="pb-4 pl-[3.25rem] pr-10 space-y-1.5">
                {safeAssumptions.map((a, i) => (
                  <li
                    key={i}
                    className="text-sm text-foreground-muted leading-relaxed flex items-start gap-2 min-w-0 break-words"
                  >
                    <span className="shrink-0 mt-1.5 w-1.5 h-1.5 rounded-full bg-foreground-muted/40" />
                    <span className="min-w-0 break-words">{normalizeDisplayText(a)}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </GlassCard>
  );
}
