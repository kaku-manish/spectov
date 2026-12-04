import { RotateCcw } from 'lucide-react';

export default function FilterBar({ children, onReset, hasActiveFilters = false }) {
  return (
    <div className="atlas-card mb-4 flex flex-wrap items-center gap-2.5 p-3">
      <div className="flex flex-1 flex-wrap items-center gap-2.5">{children}</div>
      {hasActiveFilters && onReset && (
        <button
          type="button"
          onClick={onReset}
          className="inline-flex items-center gap-1.5 rounded-xl border border-[#202420]/25 bg-[#F7F7F2] px-3 py-1.5 text-xs font-semibold text-[#202420] hover:bg-[#D5F24B]"
        >
          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Reset</span>
        </button>
      )}
    </div>
  );
}
