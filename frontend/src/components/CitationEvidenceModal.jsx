import { useEffect, useState } from 'react';
import {
  AlertCircle,
  ExternalLink,
  GitBranch,
  History,
  Search,
  ShieldAlert,
  ShieldCheck,
  X,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import ConfidenceBreakdown from './ConfidenceBreakdown';
import MemoryStatusBadge from './MemoryStatusBadge';
import { fetchMemoryEvidence } from '../services/queryService';
import {
  formatContextSummary,
  formatDateTime,
  sanitizeClientError,
} from '../utils/formatters';

export default function CitationEvidenceModal({ memoryId, onClose }) {
  const [evidence, setEvidence] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!memoryId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    fetchMemoryEvidence(memoryId)
      .then((res) => {
        if (!cancelled) setEvidence(res);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            sanitizeClientError(err, `Unable to inspect evidence for ${memoryId}.`)
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [memoryId]);

  useEffect(() => {
    function handleKey(e) {
      if (e.key === 'Escape') onClose();
    }
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [onClose]);

  if (!memoryId) return null;

  const mem = evidence?.memory;
  const source = evidence?.source;
  const confidence = evidence?.confidence;
  const conflicts = evidence?.conflicts || [];
  const decisions = evidence?.decisions || [];
  const versionChain = evidence?.version_chain || [];
  const downstream =
    evidence?.dependency_impact?.potentially_affected_entities || [];

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#202420]/50 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="citation-modal-title"
      onClick={onClose}
    >
      <div
        className="atlas-card-tactile flex max-h-[88vh] w-full max-w-3xl flex-col overflow-hidden bg-[#F7F7F2]"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-[#202420]/15 bg-white px-5 py-4">
          <div className="flex flex-wrap items-center gap-2.5">
            <h2
              id="citation-modal-title"
              className="font-mono text-sm font-bold text-[#625BF6]"
            >
              Evidence · {memoryId}
            </h2>
            {mem && <MemoryStatusBadge status={mem.status} size="sm" />}
            {mem?.assertion_type && (
              <span className="rounded border border-[#202420]/15 bg-[#EFEFE8] px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wide text-[#4C524C]">
                {mem.assertion_type}
              </span>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close evidence inspector"
            className="rounded-lg border border-[#202420]/15 bg-[#F7F7F2] p-1.5 text-[#4C524C] hover:bg-[#D5F24B] hover:text-[#202420]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-5 text-xs">
          {loading ? (
            <div className="atlas-card p-8 text-center text-[#5C635C]">
              Loading full evidence provenance, history, conflicts, and dependencies...
            </div>
          ) : error ? (
            <div className="flex items-start gap-2 rounded-xl border border-[#E76F51]/50 bg-[#E76F51]/12 p-4 text-[#8C2D15]">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E76F51]" />
              <span>{error}</span>
            </div>
          ) : mem ? (
            <>
              <div className="atlas-card space-y-2 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-heading text-sm font-bold text-[#202420]">
                    {mem.entity} · <span className="font-medium text-[#5C635C]">{mem.property}</span> ={' '}
                    <span className="font-mono text-[#625BF6]">{mem.value}</span>
                  </p>
                  {mem.previous_value && (
                    <span className="text-[11px] text-[#5C635C]">
                      Previous: <code className="text-[#9F361C]">{mem.previous_value}</code>
                    </span>
                  )}
                </div>
                <p className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3 leading-relaxed text-[#202420]">
                  “{mem.raw_text}”
                </p>

                <div className="grid grid-cols-1 gap-2 pt-2 text-[11px] text-[#4C524C] sm:grid-cols-2">
                  <div>
                    <span className="text-[#6C726B]">Context: </span>
                    <span className="font-mono font-semibold text-[#625BF6]">
                      {formatContextSummary(mem.context)}
                    </span>
                  </div>
                  <div>
                    <span className="text-[#6C726B]">Recorded At: </span>
                    <span className="font-mono text-[#202420]">
                      {formatDateTime(mem.recorded_at)}
                    </span>
                  </div>
                  <div>
                    <span className="text-[#6C726B]">Valid From: </span>
                    <span className="font-mono text-[#202420]">
                      {mem.valid_from || 'unspecified'}
                    </span>
                  </div>
                  <div>
                    <span className="text-[#6C726B]">Valid Until: </span>
                    <span className="font-mono text-[#202420]">
                      {mem.valid_until || 'present / open-ended'}
                    </span>
                  </div>
                </div>
              </div>

              <div className="atlas-card p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 font-heading font-bold text-[#202420]">
                    <ShieldCheck className="h-4 w-4 text-[#625BF6]" />
                    <span>Source Provenance</span>
                  </div>
                  {source && (
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-[10px] font-semibold ${
                        source.verified
                          ? 'border-[#202420]/25 bg-[#D5F24B]/80 text-[#202420]'
                          : 'border-[#E76F51]/45 bg-[#E76F51]/12 text-[#9F361C]'
                      }`}
                    >
                      {source.verified ? 'Verified Source' : 'Unverified Source'}
                    </span>
                  )}
                </div>
                <div className="mt-2 grid grid-cols-1 gap-2 text-[11px] text-[#3A3F3A] sm:grid-cols-3">
                  <div>
                    <span className="text-[#6C726B]">Source Name: </span>
                    <span className="font-medium text-[#202420]">
                      {source?.source_name || mem.source_name || mem.source_id}
                    </span>
                  </div>
                  <div>
                    <span className="text-[#6C726B]">Type: </span>
                    <span className="font-mono">{source?.source_type || mem.source_type || 'unknown'}</span>
                  </div>
                  <div>
                    <span className="text-[#6C726B]">Reliability: </span>
                    <span className="font-mono font-bold text-[#625BF6]">
                      {source?.reliability_score !== undefined
                        ? `${Math.round(source.reliability_score * 100)}%`
                        : 'n/a'}
                    </span>
                  </div>
                </div>
              </div>

              {confidence && <ConfidenceBreakdown confidence={confidence} />}

              {conflicts.length > 0 && (
                <div className="space-y-2 rounded-2xl border border-[#E76F51]/45 bg-[#E76F51]/10 p-4">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2 font-heading font-bold text-[#8C2D15]">
                      <ShieldAlert className="h-4 w-4 text-[#E76F51]" />
                      <span>Related Conflicts ({conflicts.length})</span>
                    </div>
                    <Link
                      to={`/conflicts?conflict_id=${encodeURIComponent(conflicts[0].conflict_id)}`}
                      onClick={onClose}
                      className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#625BF6] hover:underline"
                    >
                      Inspect in Conflict Center
                      <ExternalLink className="h-3 w-3" />
                    </Link>
                  </div>
                  <div className="space-y-1.5">
                    {conflicts.map((cnf) => (
                      <div
                        key={cnf.conflict_id}
                        className="rounded-xl border border-[#202420]/15 bg-white p-2.5 text-[11px]"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-mono font-bold text-[#625BF6]">{cnf.conflict_id}</span>
                          <span className="font-mono uppercase text-[#9F361C]">{cnf.status}</span>
                        </div>
                        <p className="mt-1 text-[#3A3F3A]">{cnf.description}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {(versionChain.length > 0 || decisions.length > 0 || downstream.length > 0) && (
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  {versionChain.length > 0 && (
                    <div className="atlas-card space-y-2 p-3.5">
                      <p className="font-heading font-bold text-[#202420]">
                        Version Chain ({versionChain.length})
                      </p>
                      <div className="space-y-1.5">
                        {versionChain.map((item) => (
                          <div
                            key={item.memory_id}
                            className={`flex items-center justify-between rounded-xl border px-2.5 py-1.5 text-[11px] ${
                              item.memory_id === mem.memory_id
                                ? 'border-[#202420] bg-[#D5F24B]/60'
                                : 'border-[#202420]/12 bg-[#F7F7F2]'
                            }`}
                          >
                            <span className="truncate font-mono text-[#202420]">
                              {item.memory_id}: {item.value}
                            </span>
                            <MemoryStatusBadge status={item.status} size="sm" />
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {(decisions.length > 0 || downstream.length > 0) && (
                    <div className="atlas-card space-y-2 p-3.5">
                      {decisions.length > 0 && (
                        <>
                          <p className="font-heading font-bold text-[#202420]">
                            Phase 4 Decision Logs ({decisions.length})
                          </p>
                          <div className="space-y-1.5">
                            {decisions.slice(0, 3).map((dec) => (
                              <div
                                key={dec.decision_id}
                                className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-2 text-[11px]"
                              >
                                <div className="flex items-center justify-between">
                                  <span className="font-mono font-bold text-[#625BF6]">
                                    {dec.selected_action || dec.recommended_action}
                                  </span>
                                  <span className="font-mono text-[#5C635C]">{dec.decision_id}</span>
                                </div>
                                <p className="mt-1 text-[#4C524C]">{dec.explanation}</p>
                              </div>
                            ))}
                          </div>
                        </>
                      )}

                      {downstream.length > 0 && (
                        <div className="pt-1">
                          <p className="mb-1 font-heading font-bold text-[#202420]">
                            Downstream Dependencies ({downstream.length})
                          </p>
                          <div className="flex flex-wrap gap-1.5">
                            {downstream.map((dep) => (
                              <span
                                key={`${dep.entity_id}-${dep.depth}`}
                                className="rounded-full border border-[#625BF6]/30 bg-[#625BF6]/10 px-2 py-0.5 text-[10px] font-semibold text-[#3F37C9]"
                              >
                                {dep.canonical_name} (hop {dep.depth})
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
            </>
          ) : null}
        </div>

        {mem && (
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#202420]/15 bg-white px-5 py-3 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to={`/explorer?memory_id=${encodeURIComponent(mem.memory_id)}`}
                onClick={onClose}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-1.5 font-semibold text-[#202420] hover:bg-[#D5F24B]"
              >
                <Search className="h-3.5 w-3.5" />
                Open in Memory Explorer
              </Link>
              <Link
                to={`/graph?entity_id=${encodeURIComponent(mem.entity_id)}`}
                onClick={onClose}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-1.5 font-semibold text-[#202420] hover:bg-[#D5F24B]"
              >
                <GitBranch className="h-3.5 w-3.5" />
                View Entity Graph
              </Link>
              <Link
                to={`/timeline?entity_id=${encodeURIComponent(mem.entity_id)}`}
                onClick={onClose}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-1.5 font-semibold text-[#202420] hover:bg-[#D5F24B]"
              >
                <History className="h-3.5 w-3.5" />
                View Timeline
              </Link>
              {conflicts.length > 0 && (
                <Link
                  to={`/conflicts?conflict_id=${encodeURIComponent(conflicts[0].conflict_id)}`}
                  onClick={onClose}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#E76F51]/45 bg-[#E76F51]/14 px-3 py-1.5 font-semibold text-[#9F361C] hover:bg-[#E76F51]/25"
                >
                  <ShieldAlert className="h-3.5 w-3.5" />
                  Conflict Center
                </Link>
              )}
            </div>
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-[#202420]/20 bg-[#EFEFE8] px-3.5 py-1.5 font-semibold text-[#202420] hover:bg-[#E6E6DE]"
            >
              Close
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
