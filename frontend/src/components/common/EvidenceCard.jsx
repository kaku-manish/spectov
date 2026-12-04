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
    <div className="rounded-xl border border-[#253247] bg-[#111d30] p-4 transition-colors hover:border-cyan-500/35">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs font-semibold text-cyan-300">
              {item.memory_id}
            </span>
            <MemoryStatusBadge status={item.status} size="sm" />
            {item.ranking_score !== undefined && item.ranking_score !== null && (
              <span className="rounded bg-[#172438] px-2 py-0.5 font-mono text-[11px] text-slate-300">
                rank {Number(item.ranking_score).toFixed(2)}
              </span>
            )}
          </div>
          <p className="text-sm font-medium text-white">
            {item.entity}{' '}
            <span className="text-slate-400">· {item.property}:</span>{' '}
            <span className="text-cyan-200">{item.value}</span>
          </p>
        </div>
        <ConfidenceIndicator score={item.confidence} compact />
      </div>

      {item.raw_text && (
        <p className="mt-2 rounded-lg bg-[#080f1e]/80 px-3 py-2 text-xs text-slate-300">
          {item.raw_text}
        </p>
      )}

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
        <div className="flex flex-wrap items-center gap-2">
          <SourceBadge
            sourceName={item.source_name || item.source_id}
            sourceType={item.source_type}
            verified={Boolean(item.source_verified)}
            reliability={item.source_reliability}
          />
          {item.context && Object.keys(item.context).length > 0 && (
            <span className="inline-flex items-center gap-1 rounded-md border border-[#253247] bg-[#080f1e] px-2 py-0.5 text-slate-300">
              <Layers className="h-3 w-3 text-slate-400" aria-hidden="true" />
              <span>
                {Object.entries(item.context)
                  .map(([k, v]) => `${k}=${v}`)
                  .join(', ')}
              </span>
            </span>
          )}
          {(item.valid_from || item.valid_until) && (
            <span className="inline-flex items-center gap-1 rounded-md border border-[#253247] bg-[#080f1e] px-2 py-0.5 text-slate-300">
              <Calendar className="h-3 w-3 text-slate-400" aria-hidden="true" />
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
            className="inline-flex items-center gap-1 text-xs font-medium text-cyan-400 hover:text-cyan-300"
          >
            <span>Inspect Evidence</span>
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        )}
      </div>
    </div>
  );
}
