import * as React from "react";
import Link from "next/link";
import { cn } from "@/lib/utils";
import { LAYOUT } from "@/lib/constants";
import { WraithLogo } from "@/components/input/hero-section";

interface HeaderProps extends React.HTMLAttributes<HTMLElement> {
  children?: React.ReactNode;
  className?: string;
}

const Header = React.forwardRef<HTMLElement, HeaderProps>(
  ({ children, className, ...props }, ref) => (
    <header
      ref={ref}
      className={cn(
        "fixed top-0 left-0 right-0 z-50 bg-zinc-900/80 backdrop-blur-xl border-b border-zinc-800/50",
        className
      )}
      style={{ height: LAYOUT.headerHeight }}
      {...props}
    >
      {children ?? (
        <div className="h-full flex items-center justify-between px-4 sm:px-6">
          <Link
            href="/"
            className="flex items-center gap-2.5 text-foreground no-underline hover:opacity-90 transition-opacity"
            aria-label="Wraith home"
          >
            <div className="w-8 h-8 rounded-lg bg-primary/20 flex items-center justify-center border border-primary/30 shrink-0">
              <WraithLogo className="w-5 h-5 text-primary" />
            </div>
            <span className="font-semibold text-foreground">Wraith</span>
          </Link>
          <span className="text-xs sm:text-sm text-foreground-muted hidden sm:inline">
            Strategic Decision Intelligence
          </span>
        </div>
      )}
    </header>
  )
);
Header.displayName = "Header";

export { Header };
