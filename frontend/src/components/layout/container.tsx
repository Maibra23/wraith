import * as React from "react";
import { cn } from "@/lib/utils";
import { LAYOUT } from "@/lib/constants";

interface ContainerProps extends React.HTMLAttributes<HTMLDivElement> {
  children: React.ReactNode;
  className?: string;
}

const Container = React.forwardRef<HTMLDivElement, ContainerProps>(
  ({ children, className, ...props }, ref) => (
    <div
      ref={ref}
      className={cn(
        "mx-auto w-full px-4 sm:px-6 lg:px-8",
        className
      )}
      style={{ maxWidth: LAYOUT.maxWidth }}
      {...props}
    >
      {children}
    </div>
  )
);
Container.displayName = "Container";

export { Container };
