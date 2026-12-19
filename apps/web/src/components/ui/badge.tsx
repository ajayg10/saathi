import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-full px-3 py-1 font-mono text-xs font-bold transition-colors",
  {
    variants: {
      variant: {
        default: "bg-ice text-navy",
        navy: "bg-navy text-frost",
        outline: "border border-line bg-white text-muted",
        warning: "bg-warn-fill text-warn-text",
        success: "bg-ok-fill text-ok-text",
        danger: "bg-bad-fill text-bad-text",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return (
    <span className={cn(badgeVariants({ variant }), className)} {...props} />
  );
}
