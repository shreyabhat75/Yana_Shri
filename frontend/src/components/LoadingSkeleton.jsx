const Skeleton = ({ className = "" }) => (
  <div className={`animate-pulse rounded-2xl bg-white/5 ${className}`} />
);

export const CardSkeleton = () => (
  <div className="space-y-3 rounded-3xl border border-white/10 bg-white/5 p-6">
    <Skeleton className="h-5 w-2/3" />
    <Skeleton className="h-3 w-full" />
    <Skeleton className="h-3 w-4/5" />
  </div>
);

export const ChartSkeleton = () => (
  <div className="space-y-3">
    <Skeleton className="h-48 w-full" />
    <div className="flex gap-2">
      <Skeleton className="h-3 w-12" />
      <Skeleton className="h-3 w-12" />
      <Skeleton className="h-3 w-12" />
    </div>
  </div>
);

export const PageSkeleton = () => (
  <div className="space-y-6">
    <Skeleton className="h-8 w-1/3" />
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
      <CardSkeleton />
      <CardSkeleton />
      <CardSkeleton />
    </div>
    <CardSkeleton />
  </div>
);

export default Skeleton;
