import * as React from "react";
import { motion, type HTMLMotionProps } from "framer-motion";
import { cn } from "@/lib/utils";
import { hoverLift } from "@/lib/animations";

interface GlassCardProps {
  children: React.ReactNode;
  className?: string;
  enableHover?: boolean;
}

const GlassCard = React.forwardRef<HTMLDivElement, GlassCardProps>(
  ({ children, className, enableHover = true }, ref) => (
    <motion.div
      ref={ref}
      className={cn(
        "bg-zinc-900/80 backdrop-blur-xl border border-zinc-800/50 rounded-2xl shadow-2xl",
        className
      )}
      {...(enableHover ? hoverLift : {})}
    >
      {children}
    </motion.div>
  )
);
GlassCard.displayName = "GlassCard";

export { GlassCard };
