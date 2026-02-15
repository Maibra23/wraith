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

// Single line to avoid hydration mismatch (server \r\n vs client \n). Use ASCII apostrophe only.
const DEFAULT_PLACEHOLDER =
  "Who's involved? (e.g. you and a friend, two teammates, you and your employer.) When do they decide: at the same time, one-after-the-other, or over and over? What can each person do? List every combination of choices and what each person gets or loses (payoffs). If it's a negotiation, what's each side's best option if no deal is reached (BATNA)? Example: Alex and Sam splitting a $60 dinner bill; each can pay $30 or leave it to the other; if both pay $30, both are fine; if one pays $60, the other pays $0; if both refuse, the waiter is stiffed and both feel bad.";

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
