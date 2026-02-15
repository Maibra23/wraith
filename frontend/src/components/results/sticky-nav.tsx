"use client";

import * as React from "react";
import { motion, useScroll, useTransform } from "framer-motion";
import { cn } from "@/lib/utils";
import type { ClassificationResult } from "@/types/analysis";

interface StickyNavProps {
  classification?: ClassificationResult;
  confidence?: number;
  onSectionClick?: (sectionId: number) => void;
}

const SECTIONS = [
  { id: 1, label: "Recommendation" },
  { id: 2, label: "Visualizations" },
  { id: 3, label: "Explanation" },
  { id: 4, label: "What-if" },
];

export function StickyNav({ classification, confidence, onSectionClick }: StickyNavProps) {
  const [activeSection, setActiveSection] = React.useState(1);
  const { scrollY } = useScroll();
  const headerOpacity = useTransform(scrollY, [50, 150], [0, 1]);
  const headerY = useTransform(scrollY, [50, 150], [-20, 0]);

  // Intersection observer to track active section
  React.useEffect(() => {
    const observers: IntersectionObserver[] = [];
    const sectionElements = SECTIONS.map((s) =>
      document.getElementById(`section-${s.id}`)
    ).filter(Boolean);

    if (sectionElements.length === 0) return;

    const callback = (entries: IntersectionObserverEntry[]) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          const id = entry.target.id.replace("section-", "");
          setActiveSection(Number(id));
        }
      });
    };

    const observer = new IntersectionObserver(callback, {
      threshold: 0.3,
      rootMargin: "-100px 0px -60% 0px",
    });

    sectionElements.forEach((el) => {
      if (el) observer.observe(el);
    });
    observers.push(observer);

    return () => {
      observers.forEach((obs) => obs.disconnect());
    };
  }, []);

  const handleDotClick = (id: number) => {
    const element = document.getElementById(`section-${id}`);
    if (element) {
      element.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    onSectionClick?.(id);
  };

  const confidencePct = confidence ? Math.round(confidence * 100) : 0;
  const gameType = classification?.primary_classification || "";

  return (
    <motion.div
      style={{ opacity: headerOpacity, y: headerY }}
      className="fixed top-0 left-0 right-0 z-40 pointer-events-none"
    >
      <div className="pointer-events-auto bg-background/95 backdrop-blur-xl border-b border-zinc-800/50 shadow-lg">
        <div className="max-w-4xl mx-auto px-4 py-3 flex items-center justify-between gap-4">
          {/* Game type & confidence */}
          <div className="flex items-center gap-3 min-w-0 flex-1">
            {gameType && (
              <div className="flex items-center gap-2 min-w-0">
                <span className="text-sm font-medium text-foreground truncate">
                  {gameType.replace(/_/g, " ")}
                </span>
                {confidencePct > 0 && (
                  <span className="text-xs text-foreground-muted tabular-nums shrink-0">
                    {confidencePct}%
                  </span>
                )}
              </div>
            )}
          </div>

          {/* Navigation dots */}
          <div className="flex items-center gap-2">
            {SECTIONS.map((section) => (
              <button
                key={section.id}
                onClick={() => handleDotClick(section.id)}
                className="group relative p-1"
                aria-label={`Go to ${section.label}`}
                title={section.label}
              >
                <div
                  className={cn(
                    "w-2 h-2 rounded-full transition-all duration-300",
                    activeSection === section.id
                      ? "bg-primary scale-125"
                      : "bg-zinc-600 hover:bg-zinc-500 group-hover:scale-110"
                  )}
                />
              </button>
            ))}
          </div>
        </div>
      </div>
    </motion.div>
  );
}
