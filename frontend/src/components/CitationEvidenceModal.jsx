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
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="citation-modal-title"
      onClick={onClose}
    >
      <div
        className="flex max-h-[88vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl border border-slate-700/80 bg-[#0b1120] shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
          <div className="flex flex-wrap items-center gap-2.5">
            <h2
              id="citation-modal-title"
              className="font-mono text-sm font-semibold text-cyan-300"
            >
              Evidence · {memoryId}
            </h2>
            {mem && <MemoryStatusBadge status={mem.status} size="sm" />}
            {mem?.assertion_type && (
              <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] uppercase tracking-wide text-slate-300">
                {mem.assertion_type}
              </span>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close evidence inspector"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-4 overflow-y-auto p-5 text-xs">
          {loading ? (
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-8 text-center text-slate-400">
              Loading full evidence provenance, history, conflicts, and dependencies...
            </div>
          ) : error ? (
            <div className="flex items-start gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-rose-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
              <span>{error}</span>
            </div>
          ) : mem ? (
            <>
              {/* Canonical Fact & Verbatim Text */}
              <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-semibold text-white">
                    {mem.entity} · <span className="text-slate-300">{mem.property}</span> ={' '}
                    <span className="font-mono text-cyan-300">{mem.value}</span>
                  </p>
                  {mem.previous_value && (
                    <span className="text-[11px] text-slate-400">
                      Previous: <code className="text-amber-300">{mem.previous_value}</code>
                    </span>
                  )}
                </div>
                <p className="rounded-lg border border-slate-800/80 bg-[#0b1120] p-3 text-slate-200 leading-relaxed">
                  “{mem.raw_text}”
                </p>

                <div className="grid grid-cols-1 gap-2 pt-2 text-[11px] text-slate-400 sm:grid-cols-2">
                  <div>
                    <span className="text-slate-500">Context: </span>
                    <span className="text-purple-300">
                      {formatContextSummary(mem.context)}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500">Recorded At: </span>
                    <span className="font-mono text-slate-300">
                      {formatDateTime(mem.recorded_at)}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500">Valid From: </span>
                    <span className="font-mono text-slate-300">
                      {mem.valid_from || 'unspecified'}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500">Valid Until: </span>
                    <span className="font-mono text-slate-300">
                      {mem.valid_until || 'present / open-ended'}
                    </span>
                  </div>
                </div>
              </div>

              {/* Source Provenance */}
              <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 font-semibold text-slate-200">
                    <ShieldCheck className="h-4 w-4 text-cyan-400" />
                    <span>Source Provenance</span>
                  </div>
                  {source && (
                    <span
                      className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${
                        source.verified
                          ? 'border-emerald-500/30 bg-emerald-500/15 text-emerald-300'
                          : 'border-amber-500/30 bg-amber-500/15 text-amber-300'
                      }`}
                    >
                      {source.verified ? 'Verified Source' : 'Unverified Source'}
                    </span>
                  )}
                </div>
                <div className="mt-2 grid grid-cols-1 gap-2 text-[11px] text-slate-300 sm:grid-cols-3">
                  <div>
                    <span className="text-slate-500">Source Name: </span>
                    <span>{source?.source_name || mem.source_name || mem.source_id}</span>
                  </div>
                  <div>
                    <span className="text-slate-500">Type: </span>
                    <span className="font-mono">{source?.source_type || mem.source_type || 'unknown'}</span>
                  </div>
                  <div>
                    <span className="text-slate-500">Reliability: </span>
                    <span className="font-mono text-cyan-300">
                      {source?.reliability_score !== undefined
                        ? `${Math.round(source.reliability_score * 100)}%`
                        : 'n/a'}
                    </span>
                  </div>
                </div>
              </div>

              {/* Phase 4 Heuristic Confidence */}
              {confidence && <ConfidenceBreakdown confidence={confidence} />}

              {/* Conflicts */}
              {conflicts.length > 0 && (
                <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4 space-y-2">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2 font-semibold text-amber-200">
                      <ShieldAlert className="h-4 w-4 text-amber-400" />
                      <span>Related Conflicts ({conflicts.length})</span>
                    </div>
                    <Link
                      to={`/conflicts?conflict_id=${encodeURIComponent(conflicts[0].conflict_id)}`}
                      onClick={onClose}
                      className="inline-flex items-center gap-1 text-[11px] font-medium text-cyan-400 hover:text-cyan-300"
                    >
                      Inspect in Conflict Center
                      <ExternalLink className="h-3 w-3" />
                    </Link>
                  </div>
                  <div className="space-y-1.5">
                    {conflicts.map((cnf) => (
                      <div
                        key={cnf.conflict_id}
                        className="rounded-lg border border-slate-800 bg-slate-950/60 p-2.5 text-[11px]"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-mono text-cyan-300">{cnf.conflict_id}</span>
                          <span className="uppercase text-amber-300">{cnf.status}</span>
                        </div>
                        <p className="mt-1 text-slate-300">{cnf.description}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Version Chain & Decisions */}
              {(versionChain.length > 0 || decisions.length > 0 || downstream.length > 0) && (
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  {versionChain.length > 0 && (
                    <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3.5 space-y-2">
                      <p className="font-semibold text-slate-200">
                        Version Chain ({versionChain.length})
                      </p>
                      <div className="space-y-1.5">
                        {versionChain.map((item) => (
                          <div
                            key={item.memory_id}
                            className={`flex items-center justify-between rounded-lg border px-2.5 py-1.5 text-[11px] ${
                              item.memory_id === mem.memory_id
                                ? 'border-cyan-500/50 bg-cyan-500/10'
                                : 'border-slate-800 bg-[#0b1120]'
                            }`}
                          >
                            <span className="truncate font-mono text-slate-200">
                              {item.memory_id}: {item.value}
                            </span>
                            <MemoryStatusBadge status={item.status} size="sm" />
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {(decisions.length > 0 || downstream.length > 0) && (
                    <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3.5 space-y-2">
                      {decisions.length > 0 && (
                        <>
                          <p className="font-semibold text-slate-200">
                            Phase 4 Decision Logs ({decisions.length})
                          </p>
                          <div className="space-y-1.5">
                            {decisions.slice(0, 3).map((dec) => (
                              <div
                                key={dec.decision_id}
                                className="rounded-lg border border-slate-800 bg-[#0b1120] p-2 text-[11px]"
                              >
                                <div className="flex items-center justify-between">
                                  <span className="font-mono text-cyan-300">
                                    {dec.selected_action || dec.recommended_action}
                                  </span>
                                  <span className="text-slate-500">{dec.decision_id}</span>
                                </div>
                                <p className="mt-1 text-slate-400">{dec.explanation}</p>
                              </div>
                            ))}
                          </div>
                        </>
                      )}

                      {downstream.length > 0 && (
                        <div className="pt-1">
                          <p className="font-semibold text-slate-200 mb-1">
                            Downstream Dependencies ({downstream.length})
                          </p>
                          <div className="flex flex-wrap gap-1.5">
                            {downstream.map((dep) => (
                              <span
                                key={`${dep.entity_id}-${dep.depth}`}
                                className="rounded-full border border-purple-500/30 bg-purple-500/10 px-2 py-0.5 text-[10px] text-purple-200"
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

        {/* Footer Deep-Links */}
        {mem && (
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-800 bg-slate-950/70 px-5 py-3 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to={`/explorer?memory_id=${encodeURIComponent(mem.memory_id)}`}
                onClick={onClose}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-slate-200 hover:border-cyan-500/50 hover:text-cyan-300"
              >
                <Search className="h-3.5 w-3.5" />
                Open in Memory Explorer
              </Link>
              <Link
                to={`/graph?entity_id=${encodeURIComponent(mem.entity_id)}`}
                onClick={onClose}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-slate-200 hover:border-cyan-500/50 hover:text-cyan-300"
              >
                <GitBranch className="h-3.5 w-3.5" />
                View Entity Graph
              </Link>
              <Link
                to={`/timeline?entity_id=${encodeURIComponent(mem.entity_id)}`}
                onClick={onClose}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-slate-200 hover:border-cyan-500/50 hover:text-cyan-300"
              >
                <History className="h-3.5 w-3.5" />
                View Timeline
              </Link>
              {conflicts.length > 0 && (
                <Link
                  to={`/conflicts?conflict_id=${encodeURIComponent(conflicts[0].conflict_id)}`}
                  onClick={onClose}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-1.5 text-amber-200 hover:bg-amber-500/20"
                >
                  <ShieldAlert className="h-3.5 w-3.5" />
                  Conflict Center
                </Link>
              )}
            </div>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg bg-slate-800 px-3 py-1.5 text-slate-300 hover:bg-slate-700"
            >
              Close
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
