"use client";

import * as React from "react";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";

interface ScenarioInputProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  disabled?: boolean;
  placeholder?: string;
  className?: string;
}

const DEFAULT_PLACEHOLDER =
  "Describe your strategic situation in plain language. For example: who are the players, what choices do they have, what are the payoffs or stakes, and what is the timing (simultaneous or sequential)?";

export function ScenarioInput({
  value,
  onChange,
  onSubmit,
  disabled = false,
  placeholder = DEFAULT_PLACEHOLDER,
  className,
}: ScenarioInputProps) {
  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
      e.preventDefault();
      onSubmit();
    }
  };

  return (
    <div className={cn("space-y-2", className)}>
      <Textarea
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={handleKeyDown}
        placeholder={placeholder}
        disabled={disabled}
        rows={4}
        minLength={10}
        className="min-h-[120px] resize-y text-base"
      />
      <div className="flex justify-between items-center text-sm text-foreground-muted">
        <span>{value.length} characters</span>
        <span className="text-xs">Cmd+Enter or Ctrl+Enter to submit</span>
      </div>
    </div>
  );
}
