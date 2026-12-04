export default function LoadingSkeleton({ rows = 4, variant = 'list' }) {
  if (variant === 'cards') {
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4" aria-busy="true">
        {Array.from({ length: rows }).map((_, idx) => (
          <div
            key={idx}
            className="atlas-card h-28 animate-pulse p-5"
          >
            <div className="h-3 w-24 rounded bg-[#E6E6DE]" />
            <div className="mt-4 h-6 w-16 rounded bg-[#EFEFE8]" />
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
          className="atlas-card h-14 animate-pulse px-4 py-3"
        >
          <div className="flex items-center justify-between gap-4">
            <div className="h-3.5 w-1/3 rounded bg-[#E6E6DE]" />
            <div className="h-3.5 w-20 rounded bg-[#EFEFE8]" />
          </div>
        </div>
      ))}
    </div>
  );
}
