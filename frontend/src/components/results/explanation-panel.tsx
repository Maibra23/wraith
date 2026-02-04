"use client";

import * as React from "react";
import { GlassCard } from "@/components/ui/glass-card";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { ChevronDown, ChevronRight, Copy, Check } from "lucide-react";

function renderMarkdown(text: string): React.ReactNode {
  if (!text.trim()) return null;
  const lines = text.split("\n");
  const out: React.ReactNode[] = [];
  let key = 0;
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (line.startsWith("## ")) {
      out.push(
        <h3 key={key++} className="text-sm font-semibold text-foreground mt-4 mb-1 first:mt-0">
          {line.slice(3)}
        </h3>
      );
    } else if (line.startsWith("### ")) {
      out.push(
        <h4 key={key++} className="text-xs font-semibold text-foreground-muted mt-3 mb-1">
          {line.slice(4)}
        </h4>
      );
    } else if (line.trim()) {
      const parts = line.split(/(\*\*[^*]+\*\*)/g).map((p, j) =>
        p.startsWith("**") && p.endsWith("**") ? (
          <strong key={j} className="font-medium text-foreground">
            {p.slice(2, -2)}
          </strong>
        ) : (
          p
        )
      );
      out.push(
        <p key={key++} className="text-sm text-foreground-muted leading-relaxed mb-2">
          {parts}
        </p>
      );
    } else {
      out.push(<br key={key++} />);
    }
  }
  return <>{out}</>;
}

interface SectionProps {
  title: string;
  content: string;
  defaultOpen?: boolean;
}

function Section({ title, content, defaultOpen = true }: SectionProps) {
  const [open, setOpen] = React.useState(defaultOpen);
  const [copied, setCopied] = React.useState(false);

  const handleCopy = async () => {
    await navigator.clipboard.writeText(content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="border-b border-zinc-800/50 last:border-0">
      <div className="flex w-full items-center justify-between gap-2 py-3">
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          className="flex flex-1 items-center gap-2 text-left"
        >
          {open ? (
            <ChevronDown className="h-4 w-4 shrink-0" />
          ) : (
            <ChevronRight className="h-4 w-4 shrink-0" />
          )}
          <span className="text-sm font-medium text-foreground">{title}</span>
        </button>
        <Button
          variant="ghost"
          size="icon"
          className="h-8 w-8 shrink-0"
          onClick={handleCopy}
        >
          {copied ? (
            <Check className="h-4 w-4 text-success" />
          ) : (
            <Copy className="h-4 w-4" />
          )}
        </Button>
      </div>
      {open && (
        <div className="pb-3 pl-6 pr-10">{renderMarkdown(content)}</div>
      )}
    </div>
  );
}

interface ExplanationPanelProps {
  reasoning: string;
  tradeoffs: string;
  assumptions: string[];
  className?: string;
}

export function ExplanationPanel({
  reasoning,
  tradeoffs,
  assumptions,
  className,
}: ExplanationPanelProps) {
  return (
    <GlassCard className={cn("p-6", className)}>
      <h2 className="text-lg font-semibold text-foreground mb-4">
        Explanation
      </h2>
      <div className="space-y-0">
        {reasoning && (
          <Section title="Reasoning" content={reasoning} defaultOpen={true} />
        )}
        {tradeoffs && (
          <Section title="Tradeoffs" content={tradeoffs} defaultOpen={false} />
        )}
        {assumptions.length > 0 && (
          <Section
            title="Assumptions"
            content={assumptions.map((a) => `- ${a}`).join("\n")}
            defaultOpen={false}
          />
        )}
      </div>
    </GlassCard>
  );
}
