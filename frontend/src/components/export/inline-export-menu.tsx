"use client";

import * as React from "react";
import { Button } from "@/components/ui/button";
import { exportToJSON } from "@/lib/export";
import type { AnalysisResult } from "@/types/analysis";
import { FileDown, FileJson, X } from "lucide-react";

interface InlineExportMenuProps {
  sessionId: string;
  data: AnalysisResult;
}

export function InlineExportMenu({ sessionId, data }: InlineExportMenuProps) {
  const [open, setOpen] = React.useState(false);
  const menuRef = React.useRef<HTMLDivElement>(null);
  const triggerRef = React.useRef<HTMLButtonElement>(null);
  const menuId = React.useId();

  // Close on click outside and on Escape
  React.useEffect(() => {
    if (!open) return;
    function handleClick(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    function handleKey(e: KeyboardEvent) {
      if (e.key !== "Escape") return;
      setOpen(false);
      triggerRef.current?.focus();
    }
    document.addEventListener("mousedown", handleClick);
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("mousedown", handleClick);
      document.removeEventListener("keydown", handleKey);
    };
  }, [open]);

  return (
    <div className="relative" ref={menuRef}>
      <Button
        ref={triggerRef}
        variant="ghost"
        size="icon"
        onClick={() => setOpen((o) => !o)}
        aria-label="Export options"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
      >
        {open ? <X className="h-5 w-5" /> : <FileDown className="h-5 w-5" />}
      </Button>

      {open && (
        <div
          id={menuId}
          className="absolute right-0 top-full mt-2 w-56 rounded-xl bg-background-card border border-line-strong z-50 py-1"
        >
          <button
            type="button"
            className="flex items-center gap-3 w-full px-4 py-2.5 text-sm text-foreground hover:bg-background-elevated transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
            onClick={() => { window.open(`/export/${sessionId}`, "_blank"); setOpen(false); }}
          >
            <FileDown className="h-4 w-4 text-foreground-muted" />
            Download PDF
          </button>
          <button
            type="button"
            className="flex items-center gap-3 w-full px-4 py-2.5 text-sm text-foreground hover:bg-background-elevated transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
            onClick={() => { exportToJSON(data); setOpen(false); }}
          >
            <FileJson className="h-4 w-4 text-foreground-muted" />
            Download JSON
          </button>
        </div>
      )}
    </div>
  );
}
