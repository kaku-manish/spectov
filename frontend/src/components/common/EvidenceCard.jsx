import { ArrowUpRight, Calendar, Layers } from 'lucide-react';
import MemoryStatusBadge from '../MemoryStatusBadge';
import ConfidenceIndicator from './ConfidenceIndicator';
import SourceBadge from './SourceBadge';

export default function EvidenceCard({
  item,
  onInspect = null,
}) {
  if (!item) return null;

  return (
    <div className="atlas-card p-4 transition-all hover:border-[#202420]/40">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs font-bold text-[#625BF6]">
              {item.memory_id}
            </span>
            <MemoryStatusBadge status={item.status} size="sm" />
            {item.ranking_score !== undefined && item.ranking_score !== null && (
              <span className="rounded-md border border-[#202420]/15 bg-[#EFEFE8] px-2 py-0.5 font-mono text-[10px] font-semibold text-[#202420]">
                rank {Number(item.ranking_score).toFixed(2)}
              </span>
            )}
          </div>
          <p className="font-heading text-sm font-bold text-[#202420]">
            {item.entity}{' '}
            <span className="font-normal text-[#5C635C]">· {item.property}:</span>{' '}
            <span className="text-[#3F37C9]">{item.value}</span>
          </p>
        </div>
        <ConfidenceIndicator score={item.confidence} compact />
      </div>

      {item.raw_text && (
        <p className="mt-2.5 rounded-xl border border-[#202420]/10 bg-[#F7F7F2] px-3 py-2 text-xs text-[#3A3F3A]">
          {item.raw_text}
        </p>
      )}

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#4C524C]">
        <div className="flex flex-wrap items-center gap-2">
          <SourceBadge
            sourceName={item.source_name || item.source_id}
            sourceType={item.source_type}
            verified={Boolean(item.source_verified)}
            reliability={item.source_reliability}
          />
          {item.context && Object.keys(item.context).length > 0 && (
            <span className="inline-flex items-center gap-1 rounded-md border border-[#625BF6]/30 bg-[#625BF6]/8 px-2 py-0.5 font-mono text-[#3F37C9]">
              <Layers className="h-3 w-3" aria-hidden="true" />
              <span>
                {Object.entries(item.context)
                  .map(([k, v]) => `${k}=${v}`)
                  .join(', ')}
              </span>
            </span>
          )}
          {(item.valid_from || item.valid_until) && (
            <span className="inline-flex items-center gap-1 rounded-md border border-[#202420]/15 bg-[#EFEFE8] px-2 py-0.5 font-mono text-[#202420]">
              <Calendar className="h-3 w-3 text-[#5C635C]" aria-hidden="true" />
              <span>
                {item.valid_from || '—'} → {item.valid_until || 'present'}
              </span>
            </span>
          )}
        </div>

        {onInspect && (
          <button
            type="button"
            onClick={() => onInspect(item)}
            className="inline-flex items-center gap-1 rounded-lg border border-[#202420]/20 bg-white px-2.5 py-1 text-xs font-semibold text-[#202420] hover:bg-[#D5F24B]"
          >
            <span>Inspect Evidence</span>
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        )}
      </div>
    </div>
  );
}
