"use client";

import { motion } from "framer-motion";
import { fadeIn, slideUp } from "@/lib/animations";

export function HeroSection() {
  return (
    <motion.section
      initial="hidden"
      animate="visible"
      variants={fadeIn}
      className="text-center py-12"
    >
      <motion.div variants={slideUp} className="flex justify-center mb-4">
        <div className="relative">
          <div
            className="w-16 h-16 rounded-2xl bg-primary/20 flex items-center justify-center border border-primary/30"
            aria-hidden
          >
            <span className="text-2xl font-bold text-primary">W</span>
          </div>
          <div
            className="absolute inset-0 rounded-2xl bg-primary/30 blur-xl -z-10"
            aria-hidden
          />
        </div>
      </motion.div>
      <motion.h1
        variants={slideUp}
        className="text-4xl sm:text-5xl font-bold gradient-text mb-2"
      >
        Wraith
      </motion.h1>
      <motion.p
        variants={slideUp}
        className="text-foreground-muted text-lg sm:text-xl"
      >
        Strategic Decision Intelligence
      </motion.p>
    </motion.section>
  );
}
