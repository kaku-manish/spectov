import { CheckCircle2, Info, XCircle } from 'lucide-react';
import MemoryStatusBadge from './MemoryStatusBadge';
import { formatContextSummary } from '../utils/formatters';

function MatchRow({ label, matched }) {
  return (
    <div className="flex items-center justify-between text-xs">
      <span className="text-slate-400">{label}</span>
      <span
        className={`inline-flex items-center gap-1 font-medium ${
          matched ? 'text-emerald-300' : 'text-rose-300'
        }`}
      >
        {matched ? (
          <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        ) : (
          <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
        )}
        {matched ? 'Yes' : 'No'}
      </span>
    </div>
  );
}

export default function RelatedMemoryComparison({ incomingFact, candidates = [] }) {
  if (!candidates || candidates.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-slate-800 bg-slate-950/50 p-3 text-xs text-slate-400">
        No semantically related existing memories found in Neo4j/ChromaDB for this candidate.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {candidates.map((cand) => {
        const simPct = Math.round((cand.semantic_similarity || 0) * 100);
        const simTone =
          cand.similarity_band === 'strong_match'
            ? 'text-cyan-300 border-cyan-500/30 bg-cyan-500/10'
            : cand.similarity_band === 'related'
              ? 'text-blue-300 border-blue-500/30 bg-blue-500/10'
              : 'text-slate-300 border-slate-700 bg-slate-800/60';

        return (
          <div
            key={`${cand.existing_memory_id}-${incomingFact?.fact_id || 'cmp'}`}
            className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 text-xs"
          >
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/80 pb-2.5">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded bg-purple-500/15 px-2 py-0.5 font-mono text-[11px] text-purple-300">
                  {cand.classification}
                </span>
                <span className="font-mono text-[11px] text-slate-400">
                  Existing: {cand.existing_memory_id}
                </span>
              </div>
              <span className={`rounded-full border px-2.5 py-0.5 font-mono text-[11px] ${simTone}`}>
                Semantic Similarity: {Number(cand.semantic_similarity).toFixed(4)} ({simPct}%)
              </span>
            </div>

            <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
              {/* Incoming Memory */}
              <div className="rounded-lg border border-cyan-500/20 bg-slate-900/60 p-3">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-cyan-300">
                  Incoming Candidate
                </p>
                <p className="mt-1.5 font-semibold text-white">
                  {incomingFact?.entity || '—'}
                </p>
                <p className="mt-0.5 font-mono text-slate-200">
                  {incomingFact?.property || '—'}: {incomingFact?.value || '—'}
                </p>
                <p className="mt-1 text-slate-400">
                  Context: {formatContextSummary(incomingFact?.context)}
                </p>
                <p className="mt-0.5 font-mono text-[11px] text-slate-500">
                  Effective: {incomingFact?.valid_from || 'Unspecified'}
                </p>
              </div>

              {/* Existing Related Memory */}
              <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Existing Memory
                  </p>
                  <MemoryStatusBadge status={cand.existing_status} size="sm" />
                </div>
                <p className="mt-1.5 font-semibold text-white">
                  {cand.existing_entity}
                </p>
                <p className="mt-0.5 font-mono text-slate-200">
                  {cand.existing_property}: {cand.existing_value}
                </p>
                <p className="mt-1 text-slate-400">
                  Context: {formatContextSummary(cand.existing_context)}
                </p>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  Source: {cand.existing_source_name || cand.existing_source_id} (
                  {cand.existing_source_verified ? 'Verified' : 'Unverified'})
                </p>
              </div>

              {/* Field Comparison Analysis */}
              <div className="flex flex-col justify-between rounded-lg border border-slate-800 bg-slate-900/60 p-3">
                <div className="space-y-1.5">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Comparison
                  </p>
                  <MatchRow label="Entity Match" matched={cand.same_entity} />
                  <MatchRow label="Property Match" matched={cand.same_property} />
                  <MatchRow label="Context Match" matched={cand.context_match} />
                  <MatchRow label="Value Match" matched={cand.value_match} />
                </div>

                <div className="mt-2.5 flex items-start gap-1.5 border-t border-slate-800 pt-2 text-[11px] text-amber-300/90">
                  <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span>{cand.note} (similarity ≠ factual confidence)</span>
                </div>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
