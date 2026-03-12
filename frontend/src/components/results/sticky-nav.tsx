"use client";

import * as React from "react";
import { motion, useScroll, useTransform, useMotionValueEvent } from "framer-motion";
import { cn } from "@/lib/utils";
import type { ClassificationResult } from "@/types/analysis";

interface StickyNavProps {
  classification?: ClassificationResult;
  confidence?: number;
  onSectionClick?: (sectionId: number) => void;
  /** When false, What-if section is hidden and nav item is omitted */
  showWhatIf?: boolean;
}

const ALL_SECTIONS = [
  { id: 1, label: "Recommendation" },
  { id: 2, label: "Visualizations" },
  { id: 3, label: "Explanation" },
  { id: 4, label: "Adjust assumptions" },
];

export function StickyNav({ classification, confidence, onSectionClick, showWhatIf = true }: StickyNavProps) {
  const sections = React.useMemo(
    () => (showWhatIf ? ALL_SECTIONS : ALL_SECTIONS.filter((s) => s.id !== 4)),
    [showWhatIf]
  );
  const [activeSection, setActiveSection] = React.useState(1);
  const { scrollY } = useScroll();
  const headerOpacity = useTransform(scrollY, [0, 80], [0, 1]);
  const headerY = useTransform(scrollY, [0, 80], [-12, 0]);
  const [navVisible, setNavVisible] = React.useState(false);
  useMotionValueEvent(scrollY, "change", (v) => setNavVisible(v > 60));

  React.useEffect(() => {
    const observers: IntersectionObserver[] = [];
    const sectionElements = sections.map((s) =>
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
  }, [sections]);

  const handleSectionClick = (id: number) => {
    const element = document.getElementById(`section-${id}`);
    if (element) {
      element.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    onSectionClick?.(id);
  };

  return (
    <motion.div
      style={{ opacity: headerOpacity, y: headerY }}
      className="fixed top-0 left-0 right-0 z-40 pointer-events-none"
    >
      <div className={cn("bg-background/95 backdrop-blur-xl border-b border-zinc-800/50 shadow-lg", navVisible ? "pointer-events-auto" : "pointer-events-none")}>
        <div className="max-w-4xl mx-auto px-2 sm:px-4 py-2 sm:py-3 flex items-center justify-center gap-1 sm:gap-4 overflow-x-auto">
          {sections.map((section) => (
            <button
              key={section.id}
              type="button"
              onClick={() => handleSectionClick(section.id)}
              className={cn(
                "text-xs sm:text-sm font-medium transition-colors rounded-md px-2 py-1 whitespace-nowrap shrink-0",
                activeSection === section.id
                  ? "text-primary bg-primary/10"
                  : "text-foreground-muted hover:text-foreground hover:bg-zinc-800/50"
              )}
              aria-label={`Go to ${section.label}`}
              aria-current={activeSection === section.id ? "true" : undefined}
            >
              {section.label}
            </button>
          ))}
        </div>
      </div>
    </motion.div>
  );
}
