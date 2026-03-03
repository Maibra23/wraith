import type { Variants, Transition } from "framer-motion";

// ---------------------------------------------------------------------------
// Core variants
// ---------------------------------------------------------------------------

export const fadeIn: Variants = {
  hidden: { opacity: 0 },
  visible: { opacity: 1, transition: { duration: 0.4 } },
  exit: { opacity: 0, transition: { duration: 0.2 } },
};

export const slideUp: Variants = {
  hidden: { opacity: 0, y: 20 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.5, ease: "easeOut" } },
  exit: { opacity: 0, y: 20, transition: { duration: 0.2 } },
};

export const slideIn: Variants = {
  hidden: { opacity: 0, x: -20 },
  visible: { opacity: 1, x: 0, transition: { duration: 0.4, ease: "easeOut" } },
  exit: { opacity: 0, x: 20, transition: { duration: 0.2 } },
};

export const scale: Variants = {
  hidden: { opacity: 0, scale: 0.95 },
  visible: { opacity: 1, scale: 1, transition: { duration: 0.3 } },
  exit: { opacity: 0, scale: 0.95, transition: { duration: 0.2 } },
};

export const stagger: Variants = {
  hidden: {},
  visible: {
    transition: {
      staggerChildren: 0.1,
      delayChildren: 0.1,
    },
  },
};

// ---------------------------------------------------------------------------
// Page transition (for AnimatePresence)
// ---------------------------------------------------------------------------

export const pageTransition: Variants = {
  initial: { opacity: 0, y: 12 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.35, ease: "easeOut" } },
  exit: { opacity: 0, y: -8, transition: { duration: 0.2 } },
};

// ---------------------------------------------------------------------------
// Scroll-triggered section reveal
// ---------------------------------------------------------------------------

export const sectionReveal: Variants = {
  hidden: { opacity: 0, y: 30 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.5, ease: "easeOut" },
  },
};

// ---------------------------------------------------------------------------
// Hover / tap presets
// ---------------------------------------------------------------------------

export const hoverLift = {
  whileHover: { y: -4, transition: { type: "spring" as const, stiffness: 300, damping: 20 } },
  whileTap: { scale: 0.97 },
};

export const hoverGlow = {
  whileHover: {
    boxShadow: "0 0 20px rgba(59, 130, 246, 0.15)",
    borderColor: "rgba(59, 130, 246, 0.3)",
    transition: { duration: 0.2 },
  },
};

// ---------------------------------------------------------------------------
// Spring transition preset
// ---------------------------------------------------------------------------

export const springTransition: Transition = {
  type: "spring",
  stiffness: 260,
  damping: 20,
};

// ---------------------------------------------------------------------------
// Enhanced animations for Approach B
// ---------------------------------------------------------------------------

export const heroEntrance: Variants = {
  hidden: { opacity: 0, scale: 0.98, y: 20 },
  visible: {
    opacity: 1,
    scale: 1,
    y: 0,
    transition: {
      duration: 0.6,
      ease: [0.22, 1, 0.36, 1],
      staggerChildren: 0.1,
      delayChildren: 0.2,
    },
  },
};

export const highlightPulse: Variants = {
  initial: { backgroundColor: "rgba(245, 158, 11, 0)" },
  highlight: {
    backgroundColor: [
      "rgba(245, 158, 11, 0.15)",
      "rgba(245, 158, 11, 0.08)",
      "rgba(245, 158, 11, 0)",
    ],
    transition: { duration: 2, ease: "easeInOut" },
  },
};

export const dataRefresh: Variants = {
  exit: { opacity: 0, y: -10, transition: { duration: 0.2 } },
  enter: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.4, delay: 0.1, ease: "easeOut" },
  },
};

export const staggerContainer: Variants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: {
      staggerChildren: 0.08,
      delayChildren: 0.1,
    },
  },
};

export const staggerItem: Variants = {
  hidden: { opacity: 0, y: 20 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.4, ease: "easeOut" },
  },
};
