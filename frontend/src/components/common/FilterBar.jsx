import { RotateCcw } from 'lucide-react';

export default function FilterBar({ children, onReset, hasActiveFilters = false }) {
  return (
    <div className="mb-4 flex flex-wrap items-center gap-2.5 rounded-xl border border-[#253247] bg-[#111d30] p-3">
      <div className="flex flex-1 flex-wrap items-center gap-2.5">{children}</div>
      {hasActiveFilters && onReset && (
        <button
          type="button"
          onClick={onReset}
          className="inline-flex items-center gap-1.5 rounded-lg border border-[#253247] bg-[#172438] px-3 py-1.5 text-xs font-medium text-slate-300 hover:border-cyan-500/40 hover:text-white"
        >
          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Reset</span>
        </button>
      )}
    </div>
  );
}
