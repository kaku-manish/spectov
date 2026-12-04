export default function LoadingSkeleton({ rows = 4, variant = 'list' }) {
  if (variant === 'cards') {
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4" aria-busy="true">
        {Array.from({ length: rows }).map((_, idx) => (
          <div
            key={idx}
            className="h-28 animate-pulse rounded-xl border border-[#253247] bg-[#111d30] p-5"
          >
            <div className="h-3 w-24 rounded bg-slate-800" />
            <div className="mt-4 h-6 w-16 rounded bg-slate-700" />
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-3" aria-busy="true">
      {Array.from({ length: rows }).map((_, idx) => (
        <div
          key={idx}
          className="h-14 animate-pulse rounded-xl border border-[#253247] bg-[#111d30] px-4 py-3"
        >
          <div className="flex items-center justify-between gap-4">
            <div className="h-3.5 w-1/3 rounded bg-slate-800" />
            <div className="h-3.5 w-20 rounded bg-slate-800" />
          </div>
        </div>
      ))}
    </div>
  );
}
