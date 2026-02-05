"use client";

import * as React from "react";
import { GlassCard } from "@/components/ui/glass-card";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { LucideIcon } from "lucide-react";

interface ExportCardProps {
  icon: LucideIcon;
  formatName: string;
  description: string;
  onDownload: () => void | Promise<void>;
  loading?: boolean;
  disabled?: boolean;
  className?: string;
}

export function ExportCard({
  icon: Icon,
  formatName,
  description,
  onDownload,
  loading = false,
  disabled = false,
  className,
}: ExportCardProps) {
  const [busy, setBusy] = React.useState(false);
  const isBusy = loading || busy;

  const handleClick = async () => {
    if (isBusy || disabled) return;
    setBusy(true);
    try {
      await Promise.resolve(onDownload());
    } finally {
      setBusy(false);
    }
  };

  return (
    <GlassCard
      className={cn(
        "p-5 flex flex-col gap-4 transition hover:border-zinc-600/50",
        className
      )}
    >
      <div className="flex items-start gap-3">
        <div className="p-2 rounded-lg bg-primary/10 text-primary shrink-0">
          <Icon className="h-5 w-5" />
        </div>
        <div className="min-w-0">
          <h3 className="font-semibold text-foreground">{formatName}</h3>
          <p className="text-sm text-foreground-muted mt-0.5">{description}</p>
        </div>
      </div>
      <Button
        onClick={handleClick}
        disabled={disabled || isBusy}
        size="sm"
        className="w-full sm:w-auto"
      >
        {isBusy ? "Preparing…" : "Download"}
      </Button>
    </GlassCard>
  );
}
