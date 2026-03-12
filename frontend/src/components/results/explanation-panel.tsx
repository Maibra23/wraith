"use client";

import * as React from "react";
import { GlassCard } from "@/components/ui/glass-card";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { normalizeDisplayText } from "@/lib/normalize-display-text";
import { PRINT_COLORS } from "@/lib/export/print-styles";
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
  "Nash equilibrium": "A stable situation where nobody wants to change their approach, because doing so would make them worse off.",
  "equilibrium": "A stable situation where everyone is playing their best response to what others are doing.",
  "dominated strategy": "An option that's always worse than another choice, no matter what anyone else does.",
  "dominant strategy": "The best choice regardless of what the other party does.",
  "Pareto efficient": "A result where you can't make anyone better off without making someone else worse off.",
  "Pareto optimal": "A result where you can't make anyone better off without making someone else worse off.",
  "BATNA": "Your best alternative if the deal falls through. A stronger backup gives you more negotiating power.",
  "mixed strategy": "Deliberately randomizing your choice to keep the other party guessing.",
  "Shapley value": "A way to fairly split value based on what each person contributes to the group.",
  "subgame perfect": "A strategy that makes sense at every decision point, not just at the start.",
  "zero-sum": "When one side's gain is exactly the other's loss, like dividing a fixed pie.",
  "minimax": "Playing it safe by preparing for the worst-case scenario.",
};

// Build regex from glossary keys (longest first to avoid partial matches)
const GLOSSARY_PATTERN = new RegExp(
  `(${Object.keys(GLOSSARY).sort((a, b) => b.length - a.length).map(k => k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join("|")})`,
  "gi"
);

/* ------------------------------------------------------------------ */
/*  Lightweight markdown renderer                                      */
/* ------------------------------------------------------------------ */

function renderMarkdown(text: string | null | undefined, printMode?: boolean): React.ReactNode {
  const s = text == null ? "" : String(text);
  if (!s.trim()) return null;
  const lines = s.split("\n");
  const out: React.ReactNode[] = [];
  let key = 0;
  const mutedStyle = printMode ? { color: PRINT_COLORS.text.muted } : undefined;
  const primaryStyle = printMode ? { color: PRINT_COLORS.text.primary } : undefined;
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (line.startsWith("### ")) {
      out.push(
        <h4
          key={key++}
          className={cn("text-xs font-semibold mt-3 mb-1 uppercase tracking-wider", !printMode && "text-foreground-muted")}
          style={mutedStyle}
        >
          {line.slice(4)}
        </h4>
      );
    } else if (line.startsWith("- ") || line.startsWith("* ")) {
      const bulletContent = line.startsWith("- ") ? line.slice(2) : line.slice(2);
      out.push(
        <li key={key++} className={cn("text-sm leading-relaxed ml-4 list-disc", !printMode && "text-foreground-muted")} style={mutedStyle}>
          {renderInline(bulletContent, printMode)}
        </li>
      );
    } else if (line.trim()) {
      out.push(
        <p key={key++} className={cn("text-sm leading-relaxed mb-2 last:mb-0", !printMode && "text-foreground-muted")} style={mutedStyle}>
          {renderInline(line, printMode)}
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
function renderWithGlossary(text: string, baseKey: number, printMode?: boolean): React.ReactNode {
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
              <span className={cn("underline decoration-dotted underline-offset-2 cursor-help", !printMode && "decoration-primary/40 text-foreground")} style={printMode ? { color: PRINT_COLORS.accent.primary } : undefined}>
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
function renderInline(text: string, printMode?: boolean): React.ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((p, j) =>
    p.startsWith("**") && p.endsWith("**") ? (
      <strong key={j} className={cn("font-medium", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>
        {renderWithGlossary(p.slice(2, -2), j * 1000, printMode)}
      </strong>
    ) : (
      <React.Fragment key={j}>{renderWithGlossary(p, j * 1000, printMode)}</React.Fragment>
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
  printMode?: boolean;
}

const EMPTY_PLACEHOLDER = "This section has no content for this analysis.";

const SECTION_ICON_STYLES_PRINT: Record<string, { bg: string; color: string }> = {
  summary: { bg: "#dbeafe", color: "#2563eb" },
  action: { bg: "#d1fae5", color: "#059669" },
  opponent_perspective: { bg: "#fef3c7", color: "#d97706" },
  outcome: { bg: "#ede9fe", color: "#7c3aed" },
  insights: { bg: "#cffafe", color: "#0891b2" },
  caveats: { bg: "#ffe4e6", color: "#e11d48" },
};

function Section({ config, content, open, onToggle, printMode }: SectionProps) {
  const [copied, setCopied] = React.useState(false);
  const Icon = config.icon;
  const hasContent = (content ?? "").trim().length > 0;
  const displayContent = hasContent ? normalizeDisplayText(content) : EMPTY_PLACEHOLDER;
  const iconStyle = printMode ? SECTION_ICON_STYLES_PRINT[config.key] : undefined;

  const handleCopy = async () => {
    if (!hasContent) return;
    await navigator.clipboard.writeText(normalizeDisplayText(content));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className={cn("border-b last:border-0", !printMode && "border-zinc-800/50")} style={printMode ? { borderColor: PRINT_COLORS.border } : undefined}>
      <div className="flex w-full items-center justify-between gap-2 py-3">
        <button
          type="button"
          onClick={onToggle}
          className="flex flex-1 items-center gap-3 text-left group cursor-pointer min-w-0 border-0 bg-transparent p-0 text-inherit"
          aria-expanded={open}
          aria-controls={`section-content-${config.key}`}
        >
          {open ? (
            <ChevronDown className={cn("h-4 w-4 shrink-0", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined} />
          ) : (
            <ChevronRight className={cn("h-4 w-4 shrink-0", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined} />
          )}
          <span className={cn("inline-flex items-center justify-center w-6 h-6 rounded-md shrink-0", !printMode && config.accentColor)} style={iconStyle}>
            <Icon className="h-3.5 w-3.5" />
          </span>
          <span className={cn("text-sm font-medium", !printMode && "text-foreground group-hover:text-primary transition-colors")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>
            {config.title}
          </span>
        </button>
        {hasContent && !printMode && (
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
          className={cn("pb-4 pl-[3.25rem] pr-10", !hasContent && "italic text-sm", !printMode && !hasContent && "text-foreground-muted")}
          style={printMode && !hasContent ? { color: PRINT_COLORS.text.muted } : undefined}
        >
          {renderMarkdown(displayContent, printMode)}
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
  /** When true, use print-optimized (white background) styling. */
  printMode?: boolean;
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
  printMode = false,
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

  const content = (
    <>
      <div className="flex items-center justify-between mb-4">
        <h3 className={cn("text-base font-semibold", !printMode && "text-foreground")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>
          Details
        </h3>
        {!printMode && (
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
        )}
      </div>
      <div className="space-y-0">
        {sectionsToShow.map(({ config, content: sectionContent }) => (
          <Section
            key={config.key}
            config={config}
            content={sectionContent}
            open={openSections[config.key] ?? false}
            onToggle={() => handleToggle(config.key)}
            printMode={printMode}
          />
        ))}

        {safeAssumptions.length > 0 && (
          <div className={cn("border-b last:border-0", !printMode && "border-zinc-800/50")} style={printMode ? { borderColor: PRINT_COLORS.border } : undefined}>
            <button
              type="button"
              onClick={() => setOpenAssumptions((o) => !o)}
              className="flex w-full items-center gap-3 py-3 text-left group cursor-pointer min-w-0 border-0 bg-transparent p-0 text-inherit"
              aria-expanded={openAssumptions}
            >
              {openAssumptions ? (
                <ChevronDown className={cn("h-4 w-4 shrink-0", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined} />
              ) : (
                <ChevronRight className={cn("h-4 w-4 shrink-0", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined} />
              )}
              <span className={cn("inline-flex items-center justify-center w-6 h-6 rounded-md shrink-0", !printMode && "bg-zinc-500/10 text-zinc-400")} style={printMode ? { backgroundColor: "#e5e7eb", color: PRINT_COLORS.text.muted } : undefined}>
                <ListChecks className="h-3.5 w-3.5" />
              </span>
              <span className={cn("text-sm font-medium", !printMode && "text-foreground group-hover:text-primary transition-colors")} style={printMode ? { color: PRINT_COLORS.text.primary } : undefined}>
                Assumptions
              </span>
              <span className={cn("text-xs", !printMode && "text-foreground-muted")} style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}>
                ({safeAssumptions.length})
              </span>
            </button>
            {openAssumptions && (
              <ul className="pb-4 pl-[3.25rem] pr-10 space-y-1.5">
                {safeAssumptions.map((a, i) => (
                  <li
                    key={i}
                    className={cn("text-sm leading-relaxed flex items-start gap-2 min-w-0 break-words", !printMode && "text-foreground-muted")}
                    style={printMode ? { color: PRINT_COLORS.text.muted } : undefined}
                  >
                    <span className={cn("shrink-0 mt-1.5 w-1.5 h-1.5 rounded-full", !printMode && "bg-foreground-muted/40")} style={printMode ? { backgroundColor: PRINT_COLORS.text.muted } : undefined} />
                    <span className="min-w-0 break-words">{normalizeDisplayText(a)}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </>
  );

  if (printMode) {
    return (
      <div
        className={cn("rounded-xl border p-6", className)}
        style={{ backgroundColor: "#f9fafb", borderColor: PRINT_COLORS.border }}
        aria-labelledby="section-explanation"
      >
        {content}
      </div>
    );
  }

  return (
    <GlassCard className={cn("p-6", className)} aria-labelledby="section-explanation" enableHover={false}>
      {content}
    </GlassCard>
  );
}
