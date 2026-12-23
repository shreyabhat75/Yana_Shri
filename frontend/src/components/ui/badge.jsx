import { cva } from "class-variance-authority";
import { cn } from "../../lib/utils";

const badgeVariants = cva(
  "inline-flex max-w-full items-center rounded-full px-3 py-1 text-xs font-semibold",
  {
    variants: {
      variant: {
        success: "bg-accent-light text-accent",
        warning: "bg-accent-light text-accent",
        danger: "bg-rose-500/20 text-rose-500",
        aurora: "bg-accent-light text-accent",
        neutral: "bg-hover text-secondary",
      },
    },
    defaultVariants: {
      variant: "neutral",
    },
  }
);

const Badge = ({ className, variant, ...props }) => (
  <span className={cn(badgeVariants({ variant }), className)} {...props} />
);

export { Badge };
