import { CheckCircle2, Info, XCircle } from 'lucide-react';
import MemoryStatusBadge from './MemoryStatusBadge';
import { formatContextSummary } from '../utils/formatters';

function MatchRow({ label, matched }) {
  return (
    <div className="flex items-center justify-between text-xs">
      <span className="text-[#5C635C]">{label}</span>
      <span
        className={`inline-flex items-center gap-1 font-semibold ${
          matched ? 'text-[#202420]' : 'text-[#E76F51]'
        }`}
      >
        {matched ? (
          <CheckCircle2 className="h-3.5 w-3.5 text-[#625BF6]" aria-hidden="true" />
        ) : (
          <XCircle className="h-3.5 w-3.5 text-[#E76F51]" aria-hidden="true" />
        )}
        {matched ? 'Yes' : 'No'}
      </span>
    </div>
  );
}

export default function RelatedMemoryComparison({ incomingFact, candidates = [] }) {
  if (!candidates || candidates.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-[#202420]/25 bg-[#F7F7F2] p-3 text-xs text-[#5C635C]">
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
            ? 'text-[#202420] border-[#202420]/30 bg-[#D5F24B]/80'
            : cand.similarity_band === 'related'
              ? 'text-[#3F37C9] border-[#625BF6]/35 bg-[#625BF6]/10'
              : 'text-[#4C524C] border-[#202420]/20 bg-[#EFEFE8]';

        return (
          <div
            key={`${cand.existing_memory_id}-${incomingFact?.fact_id || 'cmp'}`}
            className="atlas-card p-4 text-xs"
          >
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-[#202420]/10 pb-2.5">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-md border border-[#625BF6]/30 bg-[#625BF6]/10 px-2 py-0.5 font-mono text-[11px] font-semibold text-[#3F37C9]">
                  {cand.classification}
                </span>
                <span className="font-mono text-[11px] text-[#5C635C]">
                  Existing: {cand.existing_memory_id}
                </span>
              </div>
              <span className={`rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-semibold ${simTone}`}>
                Semantic Similarity: {Number(cand.semantic_similarity).toFixed(4)} ({simPct}%)
              </span>
            </div>

            <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
              <div className="rounded-xl border border-[#625BF6]/30 bg-[#EEF0FF]/45 p-3">
                <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#3F37C9]">
                  Incoming Candidate
                </p>
                <p className="mt-1.5 font-heading font-bold text-[#202420]">
                  {incomingFact?.entity || '—'}
                </p>
                <p className="mt-0.5 font-mono text-[#202420]">
                  {incomingFact?.property || '—'}: {incomingFact?.value || '—'}
                </p>
                <p className="mt-1 text-[#4C524C]">
                  Context: {formatContextSummary(incomingFact?.context)}
                </p>
                <p className="mt-0.5 font-mono text-[11px] text-[#5C635C]">
                  Effective: {incomingFact?.valid_from || 'Unspecified'}
                </p>
              </div>

              <div className="rounded-xl border border-[#202420]/15 bg-[#F7F7F2] p-3">
                <div className="flex items-center justify-between gap-2">
                  <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
                    Existing Memory
                  </p>
                  <MemoryStatusBadge status={cand.existing_status} size="sm" />
                </div>
                <p className="mt-1.5 font-heading font-bold text-[#202420]">
                  {cand.existing_entity}
                </p>
                <p className="mt-0.5 font-mono text-[#202420]">
                  {cand.existing_property}: {cand.existing_value}
                </p>
                <p className="mt-1 text-[#4C524C]">
                  Context: {formatContextSummary(cand.existing_context)}
                </p>
                <p className="mt-0.5 text-[11px] text-[#5C635C]">
                  Source: {cand.existing_source_name || cand.existing_source_id} (
                  {cand.existing_source_verified ? 'Verified' : 'Unverified'})
                </p>
              </div>

              <div className="flex flex-col justify-between rounded-xl border border-[#202420]/15 bg-white p-3">
                <div className="space-y-1.5">
                  <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
                    Comparison
                  </p>
                  <MatchRow label="Entity Match" matched={cand.same_entity} />
                  <MatchRow label="Property Match" matched={cand.same_property} />
                  <MatchRow label="Context Match" matched={cand.context_match} />
                  <MatchRow label="Value Match" matched={cand.value_match} />
                </div>

                <div className="mt-2.5 flex items-start gap-1.5 border-t border-[#202420]/10 pt-2 text-[11px] text-[#9F361C]">
                  <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#E76F51]" aria-hidden="true" />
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
