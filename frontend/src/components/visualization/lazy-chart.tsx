"use client";

import dynamic from "next/dynamic";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";

/** Skeleton shown while Recharts (PayoffChart) is loading. */
function ChartSkeleton({ className }: { className?: string }) {
  return (
    <GlassCard className={cn("p-4", className)}>
      <div className="h-[280px] w-full flex flex-col gap-3">
        <div className="h-4 w-1/3 rounded bg-background-elevated animate-pulse" />
        <div className="flex-1 flex items-end gap-2">
          {[40, 65, 45, 80, 55].map((h, i) => (
            <div
              key={i}
              className="flex-1 rounded-t bg-background-elevated animate-pulse"
              style={{ height: `${h}%` }}
            />
          ))}
        </div>
        <div className="h-3 w-full rounded bg-background-elevated animate-pulse" />
      </div>
    </GlassCard>
  );
}

/** PayoffChart with same props as the original. */
export interface LazyPayoffChartProps {
  data: Array<{ name: string; [key: string]: string | number }>;
  bars?: Array<{ dataKey: string; color: string; name?: string }>;
  className?: string;
  printMode?: boolean;
}

const PayoffChartLazy = dynamic(
  () =>
    import("@/components/visualization/payoff-chart").then((mod) => ({
      default: mod.PayoffChart,
    })),
  {
    loading: () => <ChartSkeleton />,
    ssr: false,
  }
);

export function LazyPayoffChart({
  data,
  bars,
  className,
  printMode,
}: LazyPayoffChartProps) {
  return (
    <PayoffChartLazy data={data} bars={bars} className={className} printMode={printMode} />
  );
}
