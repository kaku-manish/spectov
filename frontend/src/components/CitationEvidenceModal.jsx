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
  formatPropertyLabel,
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
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#1C201C]/45 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="citation-modal-title"
      onClick={onClose}
    >
      <div
        className="flex max-h-[88vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl border border-[#1C201C]/15 bg-[#F8F8F5] shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-[#1C201C]/10 bg-white px-5 py-4">
          <div className="flex flex-wrap items-center gap-2.5">
            <h2
              id="citation-modal-title"
              className="font-heading text-base font-bold text-[#1C201C]"
            >
              Source Evidence · <span className="font-mono text-sm text-[#625BF6]">{memoryId}</span>
            </h2>
            {mem && <MemoryStatusBadge status={mem.status} size="sm" />}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close evidence inspector"
            className="rounded-lg border border-[#1C201C]/15 bg-[#F8F8F5] p-1.5 text-[#4B524B] hover:bg-[#F2F2ED] hover:text-[#1C201C]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-5 text-xs">
          {loading ? (
            <div className="mm-card p-8 text-center text-[#6B726B]">
              Retrieving supporting evidence and provenance...
            </div>
          ) : error ? (
            <div className="flex items-start gap-2 rounded-xl border border-[#E76F51]/40 bg-orange-50 p-4 text-[#9F361C]">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E76F51]" />
              <span>{error}</span>
            </div>
          ) : mem ? (
            <>
              <div className="mm-card space-y-2.5 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-heading text-sm font-bold text-[#1C201C]">
                    {mem.entity} · <span className="font-medium text-[#6B726B]">{formatPropertyLabel(mem.property)}</span>:{' '}
                    <span className="text-[#625BF6]">{mem.value}</span>
                  </p>
                  {mem.previous_value && (
                    <span className="text-[11px] text-[#6B726B]">
                      Previous: <span className="font-mono text-[#9F361C]">{mem.previous_value}</span>
                    </span>
                  )}
                </div>
                <p className="rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-3 leading-relaxed text-[#1C201C]">
                  “{mem.raw_text}”
                </p>

                <div className="grid grid-cols-1 gap-2 pt-1 text-xs text-[#4B524B] sm:grid-cols-2">
                  <div>
                    <span className="text-[#6B726B]">Context: </span>
                    <span className="font-medium text-[#1C201C]">
                      {formatContextSummary(mem.context)}
                    </span>
                  </div>
                  <div>
                    <span className="text-[#6B726B]">Recorded: </span>
                    <span className="font-mono text-[#1C201C]">
                      {formatDateTime(mem.recorded_at)}
                    </span>
                  </div>
                  <div>
                    <span className="text-[#6B726B]">Valid From: </span>
                    <span className="font-mono text-[#1C201C]">
                      {mem.valid_from || 'Unspecified'}
                    </span>
                  </div>
                  <div>
                    <span className="text-[#6B726B]">Valid Until: </span>
                    <span className="font-mono text-[#1C201C]">
                      {mem.valid_until || 'Present'}
                    </span>
                  </div>
                </div>
              </div>

              <div className="mm-card p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 font-heading font-semibold text-[#1C201C]">
                    <ShieldCheck className="h-4 w-4 text-[#625BF6]" />
                    <span>Source Provenance</span>
                  </div>
                  {source && (
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
                        source.verified
                          ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                          : 'border-[#E76F51]/40 bg-orange-50 text-[#9F361C]'
                      }`}
                    >
                      {source.verified ? 'Verified Source' : 'Unverified Source'}
                    </span>
                  )}
                </div>
                <div className="mt-2 grid grid-cols-1 gap-2 text-xs text-[#4B524B] sm:grid-cols-3">
                  <div>
                    <span className="text-[#6B726B]">Source: </span>
                    <span className="font-medium text-[#1C201C]">
                      {source?.source_name || mem.source_name || mem.source_id}
                    </span>
                  </div>
                  <div>
                    <span className="text-[#6B726B]">Type: </span>
                    <span>{source?.source_type || mem.source_type || 'Unknown'}</span>
                  </div>
                  <div>
                    <span className="text-[#6B726B]">Reliability: </span>
                    <span className="font-mono font-semibold text-[#625BF6]">
                      {source?.reliability_score !== undefined
                        ? `${Math.round(source.reliability_score * 100)}%`
                        : 'N/A'}
                    </span>
                  </div>
                </div>
              </div>

              {confidence && <ConfidenceBreakdown confidence={confidence} />}

              {conflicts.length > 0 && (
                <div className="space-y-2 rounded-xl border border-[#E76F51]/35 bg-orange-50 p-4">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2 font-heading font-semibold text-[#9F361C]">
                      <ShieldAlert className="h-4 w-4 text-[#E76F51]" />
                      <span>Associated Conflicts ({conflicts.length})</span>
                    </div>
                    <Link
                      to={`/explorer?tab=conflicts&conflict_id=${encodeURIComponent(conflicts[0].conflict_id)}`}
                      onClick={onClose}
                      className="inline-flex items-center gap-1 text-xs font-medium text-[#625BF6] hover:underline"
                    >
                      Review in Explorer
                      <ExternalLink className="h-3 w-3" />
                    </Link>
                  </div>
                  <div className="space-y-1.5">
                    {conflicts.map((cnf) => (
                      <div
                        key={cnf.conflict_id}
                        className="rounded-lg border border-[#1C201C]/10 bg-white p-2.5 text-xs"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-mono font-semibold text-[#625BF6]">{cnf.conflict_id}</span>
                          <span className="font-mono text-[11px] uppercase text-[#9F361C]">{cnf.status}</span>
                        </div>
                        <p className="mt-1 text-[#4B524B]">{cnf.description}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {(versionChain.length > 0 || decisions.length > 0 || downstream.length > 0) && (
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  {versionChain.length > 0 && (
                    <div className="mm-card space-y-2 p-3.5">
                      <p className="font-heading font-semibold text-[#1C201C]">
                        Version History ({versionChain.length})
                      </p>
                      <div className="space-y-1.5">
                        {versionChain.map((item) => (
                          <div
                            key={item.memory_id}
                            className={`flex items-center justify-between rounded-lg border px-2.5 py-1.5 text-xs ${
                              item.memory_id === mem.memory_id
                                ? 'border-[#625BF6]/40 bg-[#625BF6]/5'
                                : 'border-[#1C201C]/10 bg-[#F8F8F5]'
                            }`}
                          >
                            <span className="truncate font-medium text-[#1C201C]">
                              {item.value}
                            </span>
                            <MemoryStatusBadge status={item.status} size="sm" />
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {(decisions.length > 0 || downstream.length > 0) && (
                    <div className="mm-card space-y-2 p-3.5">
                      {decisions.length > 0 && (
                        <>
                          <p className="font-heading font-semibold text-[#1C201C]">
                            Decision Log ({decisions.length})
                          </p>
                          <div className="space-y-1.5">
                            {decisions.slice(0, 3).map((dec) => (
                              <div
                                key={dec.decision_id}
                                className="rounded-lg border border-[#1C201C]/10 bg-[#F8F8F5] p-2 text-xs"
                              >
                                <span className="font-mono font-semibold text-[#625BF6]">
                                  {dec.selected_action || dec.recommended_action}
                                </span>
                                <p className="mt-1 text-[#4B524B]">{dec.explanation}</p>
                              </div>
                            ))}
                          </div>
                        </>
                      )}

                      {downstream.length > 0 && (
                        <div className="pt-1">
                          <p className="mb-1 font-heading font-semibold text-[#1C201C]">
                            Dependent Systems ({downstream.length})
                          </p>
                          <div className="flex flex-wrap gap-1.5">
                            {downstream.map((dep) => (
                              <span
                                key={`${dep.entity_id}-${dep.depth}`}
                                className="rounded-full border border-[#625BF6]/25 bg-[#625BF6]/10 px-2.5 py-0.5 text-[11px] font-medium text-[#4338CA]"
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
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#1C201C]/10 bg-white px-5 py-3 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to={`/explorer?memory_id=${encodeURIComponent(mem.memory_id)}`}
                onClick={onClose}
                className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium"
              >
                <Search className="h-3.5 w-3.5" />
                Open in Memory Explorer
              </Link>
              <Link
                to={`/explorer?tab=graph&entity_id=${encodeURIComponent(mem.entity_id)}`}
                onClick={onClose}
                className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium"
              >
                <GitBranch className="h-3.5 w-3.5" />
                View Knowledge Graph
              </Link>
              <Link
                to={`/explorer?tab=timeline&entity_id=${encodeURIComponent(mem.entity_id)}`}
                onClick={onClose}
                className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium"
              >
                <History className="h-3.5 w-3.5" />
                Timeline
              </Link>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="mm-btn-secondary rounded-lg px-3.5 py-1.5 font-medium"
            >
              Close
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
