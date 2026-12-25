import * as React from "react";
import Link from "next/link";
import { cn } from "@/lib/utils";
import { WraithLogo } from "@/components/layout/wraith-logo";

interface HeaderProps extends React.HTMLAttributes<HTMLElement> {
  /** Links and buttons on the right side. */
  children?: React.ReactNode;
}

const Header = React.forwardRef<HTMLElement, HeaderProps>(
  ({ children, className, ...props }, ref) => (
    <header
      ref={ref}
      className={cn("h-14 sm:h-16 flex items-center justify-between gap-4 px-4 sm:px-8", className)}
      {...props}
    >
      <Link
        href="/"
        className="focus-ring flex items-center gap-2.5 rounded-md text-foreground no-underline"
        aria-label="Wraith home"
      >
        <WraithLogo className="w-[26px] h-[26px]" />
        <span className="text-lg font-semibold">Wraith</span>
      </Link>
      {children && <div className="flex items-center gap-3 sm:gap-5">{children}</div>}
    </header>
  )
);
Header.displayName = "Header";

export { Header };
