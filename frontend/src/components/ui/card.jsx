import { cn } from "../../lib/utils";

const Card = ({ className, ...props }) => (
  <div
    className={cn(
      "min-w-0 rounded-2xl sm:rounded-3xl border border-subtle bg-card shadow-card",
      className
    )}
    {...props}
  />
);

const CardHeader = ({ className, ...props }) => (
  <div className={cn("px-4 pt-4 sm:px-6 sm:pt-6", className)} {...props} />
);

const CardTitle = ({ className, ...props }) => (
  <h3 className={cn("text-lg font-semibold text-primary", className)} {...props} />
);

const CardDescription = ({ className, ...props }) => (
  <p className={cn("text-sm text-secondary", className)} {...props} />
);

const CardContent = ({ className, ...props }) => (
  <div className={cn("p-4 sm:px-6 sm:pb-6", className)} {...props} />
);

export { Card, CardHeader, CardTitle, CardDescription, CardContent };