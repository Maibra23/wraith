"use client";

import * as React from "react";
import { useReducedMotion, useScroll, useMotionValueEvent } from "framer-motion";
import { cn } from "@/lib/utils";

interface StickyNavProps {
  /** When false, the sliders section is hidden and its nav item is omitted */
  showWhatIf?: boolean;
  left?: React.ReactNode;
  right?: React.ReactNode;
}

const ALL_SECTIONS = [
  { id: 1, label: "Recommendation" },
  { id: 2, label: "Visualizations" },
  { id: 3, label: "Explanation" },
  { id: 4, label: "Adjust assumptions" },
];

/** Takes over from the page header once that has scrolled away. */
export function StickyNav({ showWhatIf = true, left, right }: StickyNavProps) {
  const sections = React.useMemo(
    () => (showWhatIf ? ALL_SECTIONS : ALL_SECTIONS.filter((s) => s.id !== 4)),
    [showWhatIf]
  );
  const [activeSection, setActiveSection] = React.useState(1);
  const [navVisible, setNavVisible] = React.useState(false);
  const reducedMotion = useReducedMotion();
  const { scrollY } = useScroll();
  useMotionValueEvent(scrollY, "change", (v) => setNavVisible(v > 60));

  React.useEffect(() => {
    // The active section is the one crossing a line 30% down the screen, however tall it is
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) setActiveSection(Number(entry.target.id.replace("section-", "")));
        });
      },
      { rootMargin: "-30% 0px -69% 0px" }
    );
    sections.forEach((s) => {
      const el = document.getElementById(`section-${s.id}`);
      if (el) observer.observe(el);
    });
    return () => observer.disconnect();
  }, [sections]);

  if (!navVisible) return null;

  return (
    <nav aria-label="Sections of this analysis" className="fixed inset-x-0 top-0 z-40 border-b border-line bg-background">
      <div className="mx-auto flex h-14 max-w-6xl items-center gap-3 px-4 sm:px-6 lg:px-8">
        <div className="hidden shrink-0 md:block">{left}</div>
        <div className="flex min-w-0 flex-1 items-center gap-1 overflow-x-auto p-1 md:justify-center sm:gap-2">
          {sections.map((section) => (
            <button
              key={section.id}
              type="button"
              onClick={() =>
                document
                  .getElementById(`section-${section.id}`)
                  ?.scrollIntoView({ behavior: reducedMotion ? "auto" : "smooth", block: "start" })
              }
              className={cn(
                "shrink-0 whitespace-nowrap rounded-md px-2 py-1 text-sm font-medium transition-colors",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                activeSection === section.id
                  ? "bg-background-elevated text-foreground"
                  : "text-foreground-muted hover:text-foreground"
              )}
              aria-current={activeSection === section.id ? "true" : undefined}
            >
              {section.label}
            </button>
          ))}
        </div>
        <div className="shrink-0">{right}</div>
      </div>
    </nav>
  );
}
