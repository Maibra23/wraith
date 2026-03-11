"use client";

import { motion } from "framer-motion";
import { fadeIn, slideUp } from "@/lib/animations";

/** Abstract decision-tree SVG mark — exported for use in header */
export function WraithLogo({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden
    >
      {/* trunk */}
      <line x1="24" y1="38" x2="24" y2="22" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
      {/* main fork */}
      <line x1="24" y1="22" x2="14" y2="14" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
      <line x1="24" y1="22" x2="34" y2="14" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
      {/* secondary forks */}
      <line x1="14" y1="14" x2="8" y2="8" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" opacity="0.7" />
      <line x1="14" y1="14" x2="18" y2="8" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" opacity="0.7" />
      <line x1="34" y1="14" x2="30" y2="8" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" opacity="0.7" />
      <line x1="34" y1="14" x2="40" y2="8" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" opacity="0.7" />
      {/* nodes */}
      <circle cx="24" cy="38" r="3" fill="currentColor" opacity="0.3" stroke="currentColor" strokeWidth="1.5" />
      <circle cx="24" cy="22" r="2.5" fill="currentColor" opacity="0.2" stroke="currentColor" strokeWidth="1.5" />
      <circle cx="14" cy="14" r="2" fill="currentColor" opacity="0.2" stroke="currentColor" strokeWidth="1.5" />
      <circle cx="34" cy="14" r="2" fill="currentColor" opacity="0.2" stroke="currentColor" strokeWidth="1.5" />
      {/* leaf nodes */}
      <circle cx="8" cy="8" r="1.5" fill="currentColor" opacity="0.5" />
      <circle cx="18" cy="8" r="1.5" fill="currentColor" opacity="0.5" />
      <circle cx="30" cy="8" r="1.5" fill="currentColor" opacity="0.5" />
      <circle cx="40" cy="8" r="1.5" fill="currentColor" opacity="0.5" />
    </svg>
  );
}

export function HeroSection() {
  return (
    <motion.section
      initial={false}
      animate="visible"
      variants={fadeIn}
      className="py-8 text-center"
    >
      <motion.div initial={false} variants={slideUp} className="flex flex-col items-center justify-center mb-4">
        <div className="relative">
          <div
            className="w-16 h-16 rounded-2xl bg-primary/20 flex items-center justify-center border border-primary/30"
          >
            <WraithLogo className="w-10 h-10 text-primary" />
          </div>
          <div
            className="absolute inset-0 rounded-2xl bg-primary/30 blur-xl -z-10"
            aria-hidden
          />
        </div>
        <span className="font-semibold text-foreground mt-3">Wraith</span>
      </motion.div>
      <motion.h1
        initial={false}
        variants={slideUp}
        className="text-3xl sm:text-4xl font-bold text-foreground mb-2 text-center"
      >
        Decide with <span className="gradient-text">clarity</span>.
      </motion.h1>
      <motion.p
        initial={false}
        variants={slideUp}
        className="text-foreground-muted text-sm max-w-md mx-auto text-center"
      >
        Strategic Decision Intelligence for various game theory related strategies, backed by customized llm model.
      </motion.p>
    </motion.section>
  );
}
