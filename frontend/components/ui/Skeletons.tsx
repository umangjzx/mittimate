export function MetricSkeleton({ count = 4 }: { count?: number }) {
  return (
    <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-5 gap-4">
      {Array(count)
        .fill(0)
        .map((_, i) => (
          <div key={i} className="card animate-pulse">
            <div className="h-8 w-16 bg-surface rounded mb-2" />
            <div className="h-3 w-24 bg-surface rounded" />
          </div>
        ))}
    </div>
  );
}

export function TableSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div className="space-y-2">
      {Array(rows)
        .fill(0)
        .map((_, i) => (
          <div key={i} className="card h-16 animate-pulse" />
        ))}
    </div>
  );
}

export function ChartSkeleton({ height = "h-48" }: { height?: string }) {
  return <div className={`${height} bg-surface rounded-lg animate-pulse`} />;
}
