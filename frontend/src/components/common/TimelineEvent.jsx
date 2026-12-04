import { ArrowRight, Calendar } from 'lucide-react';
import MemoryStatusBadge from '../MemoryStatusBadge';
import ConfidenceIndicator from './ConfidenceIndicator';
import SourceBadge from './SourceBadge';

export default function TimelineEvent({
  memory,
  isLast = false,
  onInspect = null,
}) {
  if (!memory) return null;

  const isCorrectedFalse =
    memory.status === 'archived' && memory.metadata?.correction_reason;

  return (
    <div className="relative pl-7 pb-6">
      {!isLast && (
        <span
          className="absolute left-[9px] top-4 bottom-0 w-0.5 bg-[#253247]"
          aria-hidden="true"
        />
      )}
      <span
        className={`absolute left-0 top-1.5 h-5 w-5 rounded-full border-2 border-[#080f1e] ${
          memory.status === 'current'
            ? 'bg-emerald-400'
            : memory.status === 'disputed'
            ? 'bg-amber-400'
            : isCorrectedFalse
            ? 'bg-rose-400'
            : 'bg-blue-400'
        }`}
        aria-hidden="true"
      />

      <div className="rounded-xl border border-[#253247] bg-[#111d30] p-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs text-cyan-300">{memory.memory_id}</span>
              <MemoryStatusBadge status={memory.status} size="sm" />
              {isCorrectedFalse ? (
                <span className="rounded-full border border-rose-500/35 bg-rose-500/15 px-2 py-0.5 text-[11px] font-medium text-rose-300">
                  Corrected False Claim
                </span>
              ) : memory.status === 'historical' ? (
                <span className="rounded-full border border-blue-500/35 bg-blue-500/15 px-2 py-0.5 text-[11px] font-medium text-blue-300">
                  Valid Historical Fact
                </span>
              ) : null}
              {memory.temporal_precision && memory.temporal_precision !== 'none' && (
                <span className="rounded bg-[#172438] px-2 py-0.5 text-[11px] text-slate-300">
                  precision: {memory.temporal_precision}
                </span>
              )}
            </div>
            <p className="text-sm font-medium text-white">
              <span className="text-slate-400">{memory.property}:</span> {memory.value}
            </p>
          </div>
          <ConfidenceIndicator score={memory.confidence} compact />
        </div>

        <div className="mt-2.5 flex flex-wrap items-center gap-3 text-xs text-slate-400">
          <span className="inline-flex items-center gap-1">
            <Calendar className="h-3.5 w-3.5 text-cyan-400" aria-hidden="true" />
            <span>
              Valid: {memory.valid_from || 'Unspecified start'} →{' '}
              {memory.valid_until || (memory.status === 'current' ? 'Present' : 'Closed')}
            </span>
          </span>
          <SourceBadge
            sourceName={memory.source_name || memory.source_id}
            verified={Boolean(memory.source_verified)}
            reliability={memory.source_reliability}
          />
          {onInspect && (
            <button
              type="button"
              onClick={() => onInspect(memory)}
              className="ml-auto inline-flex items-center gap-1 text-xs font-medium text-cyan-400 hover:text-cyan-300"
            >
              <span>Inspect</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
