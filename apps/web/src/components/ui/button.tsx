import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

export const buttonVariants = cva(
  "inline-flex max-w-full items-center justify-center gap-2 whitespace-normal text-center rounded-md border-[1.6px] border-navy font-mono text-sm font-bold transition-[transform,box-shadow] hover:translate-x-[2px] hover:translate-y-[2px] focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-sky disabled:pointer-events-none disabled:opacity-50 disabled:shadow-none",
  {
    variants: {
      variant: {
        default: "bg-navy text-frost shadow-hard hover:shadow-hard-sm",
        secondary: "bg-ice text-navy shadow-hard hover:shadow-hard-sm",
        outline: "bg-white text-navy shadow-hard hover:shadow-hard-sm",
        ghost: "bg-ice text-navy shadow-hard hover:shadow-hard-sm",
        dark: "bg-ice text-navy shadow-hard-blue hover:shadow-hard-blue-sm",
        destructive: "border-bad-line bg-bad-fill text-bad-text shadow-hard hover:shadow-hard-sm",
      },
      size: {
        default: "min-h-11 px-5 py-2.5",
        sm: "min-h-9 px-3.5 py-1.5 text-xs",
        lg: "min-h-12 px-6 py-3 text-base",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, ...props }, ref) => {
    return (
      <button
        ref={ref}
        className={cn(buttonVariants({ variant, size, className }))}
        {...props}
      />
    );
  }
);
Button.displayName = "Button";
