"use client";

import * as React from "react";
import { Button } from "@/components/ui/button";
import {
  exportToJSON,
  exportToMarkdown,
} from "@/lib/export";
import type { AnalysisResult } from "@/types/analysis";
import { FileDown, FileJson, FileText, Share2, X } from "lucide-react";

interface InlineExportMenuProps {
  sessionId: string;
  data: AnalysisResult;
}

export function InlineExportMenu({ sessionId, data }: InlineExportMenuProps) {
  const [open, setOpen] = React.useState(false);
  const [copied, setCopied] = React.useState(false);
  const menuRef = React.useRef<HTMLDivElement>(null);

  // Close on click outside
  React.useEffect(() => {
    if (!open) return;
    function handleClick(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, [open]);

  const handleShare = async () => {
    const url = `${window.location.origin}/results/${sessionId}`;
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // fallback: do nothing
    }
  };

  return (
    <div className="relative" ref={menuRef}>
      <Button
        variant="ghost"
        size="icon"
        onClick={() => setOpen((o) => !o)}
        aria-label="Export options"
      >
        {open ? <X className="h-5 w-5" /> : <FileDown className="h-5 w-5" />}
      </Button>

      {open && (
        <div className="absolute right-0 top-full mt-2 w-56 rounded-xl bg-zinc-900 border border-zinc-800/60 shadow-2xl z-50 py-1">
          <button
            className="flex items-center gap-3 w-full px-4 py-2.5 text-sm text-foreground hover:bg-zinc-800/60 transition-colors"
            onClick={() => { window.location.href = `/export/${sessionId}`; setOpen(false); }}
          >
            <FileDown className="h-4 w-4 text-foreground-muted" />
            Download PDF
          </button>
          <button
            className="flex items-center gap-3 w-full px-4 py-2.5 text-sm text-foreground hover:bg-zinc-800/60 transition-colors"
            onClick={() => { exportToJSON(data); setOpen(false); }}
          >
            <FileJson className="h-4 w-4 text-foreground-muted" />
            Download JSON
          </button>
          <button
            className="flex items-center gap-3 w-full px-4 py-2.5 text-sm text-foreground hover:bg-zinc-800/60 transition-colors"
            onClick={() => { exportToMarkdown(data); setOpen(false); }}
          >
            <FileText className="h-4 w-4 text-foreground-muted" />
            Download Markdown
          </button>
          <div className="border-t border-zinc-800/60 my-1" />
          <button
            className="flex items-center gap-3 w-full px-4 py-2.5 text-sm text-foreground hover:bg-zinc-800/60 transition-colors"
            onClick={handleShare}
          >
            <Share2 className="h-4 w-4 text-foreground-muted" />
            {copied ? "Copied!" : "Copy share link"}
          </button>
          <p className="px-4 py-1.5 text-[10px] text-foreground-muted">
            Share links expire after ~60 minutes.
          </p>
        </div>
      )}
    </div>
  );
}
