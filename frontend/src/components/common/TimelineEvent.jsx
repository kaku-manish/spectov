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
          className="absolute left-[9px] top-4 bottom-0 w-0.5 bg-[#202420]/15"
          aria-hidden="true"
        />
      )}
      <span
        className={`absolute left-0 top-1.5 h-5 w-5 rounded-full border-2 border-[#F7F7F2] ${
          memory.status === 'current'
            ? 'bg-[#D5F24B] ring-1 ring-[#202420]'
            : memory.status === 'disputed'
            ? 'bg-[#E76F51]'
            : isCorrectedFalse
            ? 'bg-[#C84A2A]'
            : 'bg-[#625BF6]'
        }`}
        aria-hidden="true"
      />

      <div className="atlas-card p-4 transition-all hover:border-[#202420]/35">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs font-bold text-[#625BF6]">{memory.memory_id}</span>
              <MemoryStatusBadge status={memory.status} size="sm" />
              {isCorrectedFalse ? (
                <span className="rounded-full border border-[#E76F51]/45 bg-[#E76F51]/14 px-2 py-0.5 text-[11px] font-semibold text-[#9F361C]">
                  Corrected False Claim
                </span>
              ) : memory.status === 'historical' ? (
                <span className="rounded-full border border-[#625BF6]/35 bg-[#625BF6]/10 px-2 py-0.5 text-[11px] font-semibold text-[#3F37C9]">
                  Valid Historical Fact
                </span>
              ) : null}
              {memory.temporal_precision && memory.temporal_precision !== 'none' && (
                <span className="rounded-md border border-[#202420]/15 bg-[#EFEFE8] px-2 py-0.5 font-mono text-[10px] text-[#4C524C]">
                  precision: {memory.temporal_precision}
                </span>
              )}
            </div>
            <p className="font-heading text-sm font-bold text-[#202420]">
              <span className="font-medium text-[#5C635C]">{memory.property}:</span> {memory.value}
            </p>
          </div>
          <ConfidenceIndicator score={memory.confidence} compact />
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-[#4C524C]">
          <span className="inline-flex items-center gap-1 font-mono text-[11px]">
            <Calendar className="h-3.5 w-3.5 text-[#625BF6]" aria-hidden="true" />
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
              className="ml-auto inline-flex items-center gap-1 rounded-lg border border-[#202420]/20 bg-[#F7F7F2] px-2.5 py-1 text-xs font-semibold text-[#202420] hover:bg-[#D5F24B]"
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
