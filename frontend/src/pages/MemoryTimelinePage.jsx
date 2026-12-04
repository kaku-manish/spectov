import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { AlertCircle, ArrowUpRight, Clock, History, ShieldCheck } from 'lucide-react';
import ConfidenceBreakdown from '../components/ConfidenceBreakdown';
import MemoryStatusBadge from '../components/MemoryStatusBadge';
import PageHeader from '../components/PageHeader';
import { fetchEntities, fetchTimeline } from '../services/memoryService';
import { getMemoryConfidence } from '../services/reasoningService';
import { formatContextSummary, formatDateTime, sanitizeClientError } from '../utils/formatters';

export default function MemoryTimelinePage() {
  const [searchParams] = useSearchParams();
  const requestedEntityId = searchParams.get('entity_id') || '';
  const [entities, setEntities] = useState([]);
  const [selectedEntityId, setSelectedEntityId] = useState(requestedEntityId);
  const [contextFilter, setContextFilter] = useState('');
  const [timeline, setTimeline] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [confidenceByMemory, setConfidenceByMemory] = useState({});
  const [loadingConfId, setLoadingConfId] = useState(null);
  const [propertyFilter, setPropertyFilter] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  async function handleInspectConfidence(memoryId) {
    if (confidenceByMemory[memoryId]) {
      setConfidenceByMemory((prev) => {
        const next = { ...prev };
        delete next[memoryId];
        return next;
      });
      return;
    }
    setLoadingConfId(memoryId);
    try {
      const breakdown = await getMemoryConfidence(memoryId);
      setConfidenceByMemory((prev) => ({ ...prev, [memoryId]: breakdown }));
    } catch {
      // Keep UI responsive
    } finally {
      setLoadingConfId(null);
    }
  }

  useEffect(() => {
    setLoading(true);
    fetchEntities({ limit: 100 })
      .then((res) => {
        const items = res.items || [];
        setEntities(items);
        if (requestedEntityId) {
          setSelectedEntityId(requestedEntityId);
        } else if (items.length > 0) {
          setSelectedEntityId(items[0].entity_id);
        } else {
          setLoading(false);
        }
      })
      .catch((err) => {
        setError(sanitizeClientError(err, 'Unable to load entities from Neo4j.'));
        setLoading(false);
      });
  }, [requestedEntityId]);

  useEffect(() => {
    if (!selectedEntityId) return;
    setLoading(true);
    setError(null);
    fetchTimeline(selectedEntityId, contextFilter || null)
      .then((res) => setTimeline(res))
      .catch((err) => {
        setTimeline(null);
        setError(sanitizeClientError(err, 'Unable to load memory timeline.'));
      })
      .finally(() => setLoading(false));
  }, [selectedEntityId, contextFilter]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Memory Timeline"
        subtitle="Chronological history of entity memory versions, validity intervals, and SUPERSEDES transitions."
        badge={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#625BF6]/35 bg-[#625BF6]/10 px-3 py-1 text-xs font-bold text-[#3F37C9]">
            <History className="h-3.5 w-3.5 text-[#625BF6]" aria-hidden="true" />
            Temporal Audit View
          </span>
        }
      />

      <section className="atlas-card flex flex-wrap items-center gap-4 p-4">
        <div className="flex items-center gap-2.5">
          <label className="font-mono text-[11px] font-bold uppercase tracking-wider text-[#5C635C]">
            Entity:
          </label>
          <select
            value={selectedEntityId}
            onChange={(e) => {
              setContextFilter('');
              setSelectedEntityId(e.target.value);
            }}
            disabled={entities.length === 0}
            className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-2 text-xs font-medium text-[#202420] focus:border-[#625BF6] focus:outline-none"
          >
            {entities.length === 0 ? (
              <option value="">No entities stored</option>
            ) : (
              entities.map((ent) => (
                <option key={ent.entity_id} value={ent.entity_id}>
                  {ent.canonical_name} ({ent.memory_count} memories)
                </option>
              ))
            )}
          </select>
        </div>

        <div className="flex items-center gap-2.5">
          <label className="font-mono text-[11px] font-bold uppercase tracking-wider text-[#5C635C]">
            Context:
          </label>
          <select
            value={contextFilter}
            onChange={(e) => setContextFilter(e.target.value)}
            className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-2 text-xs font-medium text-[#202420] focus:border-[#625BF6] focus:outline-none"
          >
            <option value="">All Contexts</option>
            {(timeline?.available_contexts || []).map((ctx) => (
              <option key={ctx} value={ctx}>
                {ctx}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-2">
          <label className="font-mono text-[11px] font-bold uppercase tracking-wider text-[#5C635C]">
            Property:
          </label>
          <input
            type="text"
            value={propertyFilter}
            onChange={(e) => setPropertyFilter(e.target.value)}
            placeholder="e.g., python_version"
            className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-2 text-xs text-[#202420] placeholder:text-[#6C726B] focus:border-[#625BF6] focus:outline-none"
          />
        </div>

        <div className="flex items-center gap-2">
          <input
            type="date"
            aria-label="Timeline valid from"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-2.5 py-2 text-xs text-[#202420] focus:border-[#625BF6] focus:outline-none"
          />
          <span className="text-xs text-[#5C635C]">→</span>
          <input
            type="date"
            aria-label="Timeline valid until"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-2.5 py-2 text-xs text-[#202420] focus:border-[#625BF6] focus:outline-none"
          />
        </div>
      </section>

      {error && (
        <div className="flex items-start gap-2.5 rounded-2xl border border-[#E76F51]/50 bg-[#E76F51]/12 p-4 text-xs text-[#8C2D15]">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E76F51]" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="atlas-card p-8 text-center text-sm text-[#5C635C]">
          Loading chronological timeline...
        </div>
      ) : !timeline || timeline.entries.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[#202420]/25 bg-white/80 p-10 text-center">
          <Clock className="mx-auto h-8 w-8 text-[#625BF6]/50" aria-hidden="true" />
          <p className="mt-3 font-heading text-sm font-bold text-[#202420]">
            No timeline entries found
          </p>
          <p className="mt-1 text-xs text-[#5C635C]">
            Select another entity or context, or store memories to track temporal evolution.
          </p>
        </div>
      ) : (
        <div className="relative space-y-5 pl-6 before:absolute before:top-2 before:bottom-2 before:left-2.5 before:w-0.5 before:bg-[#202420]/20">
          {timeline.entries
            .filter((entry) => {
              const mem = entry.memory;
              if (
                propertyFilter.trim() &&
                !String(mem.property || '')
                  .toLowerCase()
                  .includes(propertyFilter.trim().toLowerCase())
              ) {
                return false;
              }
              const vf = String(mem.valid_from || mem.recorded_at || '').slice(0, 10);
              if (dateFrom && vf && vf < dateFrom) return false;
              if (dateTo && vf && vf > dateTo) return false;
              return true;
            })
            .map((entry) => {
              const mem = entry.memory;
              const isCorrectedFalse =
                mem.status === 'archived' && Boolean(mem.metadata?.correction_reason);
              const highlightBorder =
                mem.status === 'current'
                  ? 'border-[#202420] shadow-[3px_3px_0px_0px_#D5F24B]'
                  : mem.status === 'scheduled'
                    ? 'border-[#625BF6]/45'
                    : mem.status === 'disputed'
                      ? 'border-[#E76F51]/60'
                      : 'border-[#202420]/15';

              return (
                <article
                  key={mem.memory_id}
                  className={`atlas-card relative p-5 ${highlightBorder}`}
                >
                  <span
                    className={`absolute top-6 -left-[22px] h-3.5 w-3.5 rounded-full border-2 border-[#F7F7F2] ${
                      mem.status === 'current'
                        ? 'bg-[#D5F24B] ring-1 ring-[#202420]'
                        : mem.status === 'scheduled'
                          ? 'bg-[#625BF6]'
                          : mem.status === 'disputed'
                            ? 'bg-[#E76F51]'
                            : 'bg-[#717871]'
                    }`}
                  />

                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded border border-[#202420]/20 bg-[#D5F24B]/70 px-2 py-0.5 font-mono text-[11px] font-bold text-[#202420]">
                          v{mem.version}
                        </span>
                        <span className="font-mono text-xs text-[#5C635C]">
                          {mem.memory_id}
                        </span>
                        <h2 className="font-heading text-sm font-bold text-[#202420]">
                          {mem.entity} · <span className="text-[#625BF6]">{mem.property}</span>{' '}
                          = <span className="font-mono">{mem.value}</span>
                        </h2>
                      </div>
                      <p className="mt-1.5 text-sm text-[#3A3F3A]">{mem.raw_text}</p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <MemoryStatusBadge status={mem.status} />
                      {isCorrectedFalse ? (
                        <span className="rounded-full border border-[#E76F51]/45 bg-[#E76F51]/14 px-2 py-0.5 text-[10px] font-semibold text-[#9F361C]">
                          Corrected False Claim
                        </span>
                      ) : mem.status === 'historical' ? (
                        <span className="rounded-full border border-[#625BF6]/35 bg-[#625BF6]/10 px-2 py-0.5 text-[10px] font-semibold text-[#3F37C9]">
                          Valid Historical Fact
                        </span>
                      ) : null}
                      {mem.temporal_precision && mem.temporal_precision !== 'none' && (
                        <span className="rounded border border-[#202420]/15 bg-[#EFEFE8] px-2 py-0.5 font-mono text-[10px] text-[#4C524C]">
                          precision: {mem.temporal_precision}
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="mt-4 grid grid-cols-1 gap-3 border-t border-[#202420]/10 pt-3 text-xs text-[#4C524C] sm:grid-cols-3">
                    <div>
                      <span className="text-[#6C726B]">Validity Window: </span>
                      <span className="font-mono font-semibold text-[#202420]">
                        {mem.valid_from || '—'} → {mem.valid_until || '∞'}
                      </span>
                    </div>
                    <div>
                      <span className="text-[#6C726B]">Context: </span>
                      <span className="font-mono font-semibold text-[#625BF6]">
                        {formatContextSummary(mem.context)}
                      </span>
                    </div>
                    <div>
                      <span className="text-[#6C726B]">Source: </span>
                      <span className="font-medium text-[#202420]">
                        {mem.source_name || mem.source_id} (
                        {mem.source_verified ? 'Verified' : 'Unverified'})
                      </span>
                    </div>
                  </div>

                  {(entry.supersedes_memory_id || entry.superseded_by_memory_id) && (
                    <div className="mt-3 flex flex-wrap gap-2 text-[11px]">
                      {entry.supersedes_memory_id && (
                        <span className="inline-flex items-center gap-1 rounded-lg border border-[#625BF6]/35 bg-[#625BF6]/10 px-2.5 py-1 font-mono font-semibold text-[#3F37C9]">
                          <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
                          SUPERSEDES {entry.supersedes_memory_id}
                        </span>
                      )}
                      {entry.superseded_by_memory_id && (
                        <span className="inline-flex items-center gap-1 rounded-lg border border-[#202420]/15 bg-[#EFEFE8] px-2.5 py-1 font-mono text-[#4C524C]">
                          Superseded by {entry.superseded_by_memory_id}
                        </span>
                      )}
                    </div>
                  )}

                  <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[#202420]/10 pt-3 text-xs">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="inline-flex items-center gap-1 rounded-md border border-[#202420]/15 bg-[#F7F7F2] px-2 py-0.5 font-mono text-[11px] font-semibold text-[#202420]">
                        <ShieldCheck className="h-3 w-3 text-[#625BF6]" />
                        Score:{' '}
                        {mem.confidence !== null && mem.confidence !== undefined
                          ? `${Math.round(Number(mem.confidence) * 100)}%`
                          : 'Pending Evaluation'}
                      </span>
                      {(entry.events || []).slice(0, 3).map((ev) => (
                        <span
                          key={ev.event_id}
                          className="rounded border border-[#202420]/12 bg-[#EFEFE8] px-2 py-0.5 font-mono text-[10px] text-[#4C524C]"
                          title={ev.reason}
                        >
                          {ev.action} · {formatDateTime(ev.timestamp)}
                        </span>
                      ))}
                    </div>

                    <button
                      type="button"
                      onClick={() => handleInspectConfidence(mem.memory_id)}
                      className="rounded-lg border border-[#625BF6]/35 bg-[#625BF6]/10 px-3 py-1 text-[11px] font-semibold text-[#3F37C9] hover:bg-[#625BF6]/20"
                    >
                      {loadingConfId === mem.memory_id
                        ? 'Computing Breakdown...'
                        : confidenceByMemory[mem.memory_id]
                          ? 'Hide Confidence Breakdown'
                          : 'Inspect Confidence Breakdown'}
                    </button>
                  </div>

                  {confidenceByMemory[mem.memory_id] && (
                    <div className="mt-3">
                      <ConfidenceBreakdown confidence={confidenceByMemory[mem.memory_id]} />
                    </div>
                  )}
                </article>
              );
            })}
        </div>
      )}
    </div>
  );
}
