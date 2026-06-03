import { cva } from "class-variance-authority";
import { cn } from "../../lib/utils";

const badgeVariants = cva(
  "inline-flex items-center rounded-full px-3 py-1 text-xs font-semibold",
  {
    variants: {
      variant: {
        success: "bg-aurora-500/20 text-aurora-400",
        warning: "bg-ember-400/20 text-ember-400",
        danger: "bg-rose-500/20 text-rose-500",
        aurora: "bg-aurora-500/20 text-aurora-300",
        neutral: "bg-white/10 text-white/70",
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
