"use client";

import * as React from "react";
import { GlassCard } from "@/components/ui/glass-card";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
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
} from "lucide-react";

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
    } else if (line.startsWith("- ")) {
      out.push(
        <li key={key++} className="text-sm text-foreground-muted leading-relaxed ml-4 list-disc">
          {renderInline(line.slice(2))}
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

/** Render inline bold markers */
function renderInline(text: string): React.ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((p, j) =>
    p.startsWith("**") && p.endsWith("**") ? (
      <strong key={j} className="font-medium text-foreground">
        {p.slice(2, -2)}
      </strong>
    ) : (
      <React.Fragment key={j}>{p}</React.Fragment>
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
  { key: "caveats", title: "Important Caveats", icon: AlertTriangle, accentColor: "bg-rose-500/10 text-rose-400" },
];

interface SectionProps {
  config: SectionConfig;
  content: string | undefined;
  defaultOpen?: boolean;
}

const EMPTY_PLACEHOLDER = "No content for this section.";

function Section({ config, content, defaultOpen = true }: SectionProps) {
  const [open, setOpen] = React.useState(defaultOpen);
  const [copied, setCopied] = React.useState(false);
  const Icon = config.icon;
  const hasContent = (content ?? "").trim().length > 0;
  const displayContent = hasContent ? content! : EMPTY_PLACEHOLDER;

  const handleCopy = async () => {
    if (!hasContent) return;
    await navigator.clipboard.writeText(content!);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="border-b border-zinc-800/50 last:border-0">
      <div className="flex w-full items-center justify-between gap-2 py-3">
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          className="flex flex-1 items-center gap-3 text-left group"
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
            onClick={handleCopy}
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
        <div className={cn("pb-4 pl-[3.25rem] pr-10", !hasContent && "text-foreground-muted italic text-sm")}>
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
}: ExplanationPanelProps) {
  const sectionData: Record<string, string> = {
    summary: summary ?? "",
    action: action ?? "",
    opponent_perspective: opponent_perspective ?? "",
    outcome: outcome ?? "",
    insights: insights ?? "",
    caveats: caveats ?? "",
  };

  const safeAssumptions = assumptions ?? [];
  // Always show all 6 sections so the explanation is clearly divided into 6 parts; use placeholder when empty
  const sectionsToShow = SECTIONS.map((config) => ({
    config,
    content: (sectionData[config.key] ?? "").trim() || undefined,
  }));

  return (
    <GlassCard className={cn("p-6", className)} aria-labelledby="section-explanation">
      <h3 className="text-base font-semibold text-foreground mb-4">
        Details
      </h3>
      <div className="space-y-0">
        {sectionsToShow.map(({ config, content }) => (
          <Section
            key={config.key}
            config={config}
            content={content}
            defaultOpen={true}
          />
        ))}

        {safeAssumptions.length > 0 && (
          <div className="border-b border-zinc-800/50 last:border-0">
            <div className="flex w-full items-center gap-3 py-3">
              <div className="w-4" /> {/* spacer for chevron alignment */}
              <span className="inline-flex items-center justify-center w-6 h-6 rounded-md shrink-0 bg-zinc-500/10 text-zinc-400">
                <ListChecks className="h-3.5 w-3.5" />
              </span>
              <span className="text-sm font-medium text-foreground">
                Assumptions
              </span>
            </div>
            <ul className="pb-4 pl-[3.25rem] pr-10 space-y-1.5">
              {safeAssumptions.map((a, i) => (
                <li
                  key={i}
                  className="text-sm text-foreground-muted leading-relaxed flex items-start gap-2 min-w-0 break-words"
                >
                  <span className="shrink-0 mt-1.5 w-1.5 h-1.5 rounded-full bg-foreground-muted/40" />
                  <span className="min-w-0 break-words">{a}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </GlassCard>
  );
}
