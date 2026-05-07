import { cn } from "../../lib/utils";

const Card = ({ className, ...props }) => (
  <div
    className={cn(
      "rounded-3xl border border-white/10 bg-white/5 backdrop-blur-xl shadow-glass",
      className
    )}
    {...props}
  />
);

const CardHeader = ({ className, ...props }) => (
  <div className={cn("px-6 pt-6", className)} {...props} />
);

const CardTitle = ({ className, ...props }) => (
  <h3 className={cn("text-lg font-semibold", className)} {...props} />
);

const CardDescription = ({ className, ...props }) => (
  <p className={cn("text-sm text-white/60", className)} {...props} />
);

const CardContent = ({ className, ...props }) => (
  <div className={cn("px-6 pb-6 pt-4", className)} {...props} />
);

export { Card, CardHeader, CardTitle, CardDescription, CardContent };
