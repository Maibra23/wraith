import * as React from "react";
import { cn } from "@/lib/utils";
import { LAYOUT } from "@/lib/constants";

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
        <div className="h-full flex items-center px-4">
          <span className="font-semibold text-foreground">Wraith</span>
        </div>
      )}
    </header>
  )
);
Header.displayName = "Header";

export { Header };
