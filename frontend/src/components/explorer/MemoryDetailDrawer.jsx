import { useState } from 'react';
import {
  Archive,
  ChevronDown,
  ChevronUp,
  Edit3,
  GitBranch,
  GitCommitHorizontal,
  History,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import ConfidenceBreakdown from '../ConfidenceBreakdown';
import MemoryStatusBadge from '../MemoryStatusBadge';
import ConfidenceIndicator from '../common/ConfidenceIndicator';
import DecisionBadge from '../common/DecisionBadge';
import Drawer from '../common/Drawer';
import {
  formatContextSummary,
  formatDateTime,
  formatPropertyLabel,
} from '../../utils/formatters';

export default function MemoryDetailDrawer({
  memory,
  evidence,
  relatedMemories = [],
  dependencies = null,
  history,
  events = [],
  sources = [],
  detailLoading = false,
  actionBusy = false,
  actionError = null,
  onClose,
  onSaveMetadata,
  onSupersede,
  onArchive,
  onOpenConflict,
  onOpenGraph,
}) {
  const [editingMeta, setEditingMeta] = useState(false);
  const [editTags, setEditTags] = useState(() => (memory?.tags || []).join(', '));
  const [editReason, setEditReason] = useState('Updated metadata tags');

  const [superseding, setSuperseding] = useState(false);
  const [supersedeForm, setSupersedeForm] = useState(() => ({
    value: memory?.value || '',
    raw_text: '',
    source_id: memory?.source_id || '',
    valid_from: '',
    reason: 'Manual update',
  }));
  const [showConfidenceDetail, setShowConfidenceDetail] = useState(false);

  if (!memory) return null;

  const versions = evidence?.version_chain?.length
    ? evidence.version_chain
    : history?.versions || [memory];
  const conflicts = evidence?.conflicts || [];
  const decisions = evidence?.decisions || [];
  const depDownstream =
    evidence?.dependency_impact?.potentially_affected_entities || [];
  const depUpstream = dependencies?.depends_on || [];

  const confidenceScore =
    evidence?.confidence?.confidence_score ?? memory.confidence;

  return (
    <Drawer
      open={Boolean(memory)}
      title={`${memory.entity} · ${formatPropertyLabel(memory.property)}`}
      subtitle={`${formatContextSummary(memory.context)} · ${memory.memory_id}`}
      onClose={onClose}
      widthClass="max-w-2xl"
    >
      <div className="space-y-5 text-xs">
        {actionError && (
          <div className="rounded-xl border border-[#E76F51]/40 bg-orange-50 p-3 text-[#9F361C]">
            {actionError}
          </div>
        )}

        {/* 1. Full Memory Information */}
        <section className="mm-card space-y-3 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <MemoryStatusBadge status={memory.status} />
              <span className="rounded-md bg-[#F2F2ED] px-2.5 py-0.5 font-medium text-[#4338CA]">
                {formatContextSummary(memory.context)}
              </span>
            </div>
            <ConfidenceIndicator score={confidenceScore} />
          </div>

          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
              Value
            </p>
            <p className="mt-0.5 font-heading text-base font-bold text-[#1C201C]">
              {memory.value}
            </p>
          </div>

          <p className="rounded-xl bg-[#F8F8F5] p-3 leading-relaxed text-[#4B524B]">
            “{memory.raw_text}”
          </p>

          <div className="grid grid-cols-2 gap-3 border-t border-[#1C201C]/10 pt-3">
            <div>
              <span className="text-[#6B726B]">Valid From: </span>
              <span className="font-mono font-medium text-[#1C201C]">
                {memory.valid_from || 'Unspecified'}
              </span>
            </div>
            <div>
              <span className="text-[#6B726B]">Valid Until: </span>
              <span className="font-mono font-medium text-[#1C201C]">
                {memory.valid_until || 'Present'}
              </span>
            </div>
          </div>
        </section>

        {/* 2. Source Provenance & Confidence */}
        <section className="mm-card space-y-3 p-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-1.5 font-heading text-sm font-bold text-[#1C201C]">
              <ShieldCheck className="h-4 w-4 text-[#625BF6]" />
              Source Provenance
            </div>
            <span
              className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
                memory.source_verified
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                  : 'border-[#E76F51]/40 bg-orange-50 text-[#9F361C]'
              }`}
            >
              {memory.source_verified ? 'Verified' : 'Unverified'}
            </span>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 text-[#4B524B]">
            <span>
              <strong className="text-[#1C201C]">{memory.source_name || memory.source_id}</strong>
              {memory.source_type ? ` (${memory.source_type})` : ''}
            </span>
            {memory.source_reliability !== undefined && memory.source_reliability !== null && (
              <span className="font-mono">
                Reliability: {Math.round(Number(memory.source_reliability) * 100)}%
              </span>
            )}
          </div>

          {evidence?.confidence && (
            <div>
              <button
                type="button"
                onClick={() => setShowConfidenceDetail((v) => !v)}
                className="inline-flex items-center gap-1 font-medium text-[#625BF6] hover:underline"
              >
                {showConfidenceDetail ? (
                  <ChevronUp className="h-3.5 w-3.5" />
                ) : (
                  <ChevronDown className="h-3.5 w-3.5" />
                )}
                {showConfidenceDetail ? 'Hide confidence factors' : 'View confidence factors'}
              </button>
              {showConfidenceDetail && (
                <div className="mt-2">
                  <ConfidenceBreakdown confidence={evidence.confidence} compact />
                </div>
              )}
            </div>
          )}
        </section>

        {/* Actions */}
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={memory.status === 'archived' || actionBusy}
            onClick={() => {
              setEditTags((memory.tags || []).join(', '));
              setEditingMeta((v) => !v);
              setSuperseding(false);
            }}
            className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 font-semibold disabled:opacity-40"
          >
            <Edit3 className="h-3.5 w-3.5" />
            Edit Tags
          </button>
          <button
            type="button"
            disabled={
              ['archived', 'historical', 'rejected'].includes(memory.status) || actionBusy
            }
            onClick={() => {
              setSupersedeForm({
                value: memory.value,
                raw_text: '',
                source_id: memory.source_id,
                valid_from: '',
                reason: 'Manual update',
              });
              setSuperseding((v) => !v);
              setEditingMeta(false);
            }}
            className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 font-semibold text-[#625BF6] disabled:opacity-40"
          >
            <GitCommitHorizontal className="h-3.5 w-3.5" />
            Update Version
          </button>
          <button
            type="button"
            disabled={memory.status === 'archived' || actionBusy}
            onClick={() => onArchive(memory)}
            className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 font-semibold text-[#9F361C] hover:bg-orange-50 disabled:opacity-40"
          >
            <Archive className="h-3.5 w-3.5" />
            Archive
          </button>
          {onOpenGraph && (
            <button
              type="button"
              onClick={() => onOpenGraph(memory.entity_id)}
              className="mm-btn-secondary ml-auto inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 font-semibold"
            >
              <GitBranch className="h-3.5 w-3.5 text-[#625BF6]" />
              View in Graph
            </button>
          )}
        </div>

        {editingMeta && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              await onSaveMetadata(memory, editTags, editReason);
              setEditingMeta(false);
            }}
            className="mm-card space-y-2.5 bg-[#F8F8F5] p-3.5"
          >
            <p className="font-heading font-semibold text-[#1C201C]">Edit Tags</p>
            <input
              value={editTags}
              onChange={(e) => setEditTags(e.target.value)}
              placeholder="Comma-separated tags"
              className="w-full rounded-xl border border-[#1C201C]/15 bg-white px-3 py-1.5"
            />
            <input
              required
              value={editReason}
              onChange={(e) => setEditReason(e.target.value)}
              placeholder="Reason for edit"
              className="w-full rounded-xl border border-[#1C201C]/15 bg-white px-3 py-1.5"
            />
            <button
              type="submit"
              disabled={actionBusy}
              className="mm-btn-primary w-full rounded-xl py-1.5 font-semibold"
            >
              Save Tags
            </button>
          </form>
        )}

        {superseding && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              await onSupersede(memory, supersedeForm);
              setSuperseding(false);
            }}
            className="mm-card space-y-2.5 border-[#625BF6]/30 bg-[#625BF6]/5 p-3.5"
          >
            <p className="font-heading font-semibold text-[#4338CA]">
              Create Newer Version (Marks current as Historical)
            </p>
            <input
              required
              value={supersedeForm.value}
              onChange={(e) => setSupersedeForm((p) => ({ ...p, value: e.target.value }))}
              placeholder="New value"
              className="w-full rounded-xl border border-[#1C201C]/15 bg-white px-3 py-1.5"
            />
            <input
              required
              value={supersedeForm.raw_text}
              onChange={(e) => setSupersedeForm((p) => ({ ...p, raw_text: e.target.value }))}
              placeholder="New statement"
              className="w-full rounded-xl border border-[#1C201C]/15 bg-white px-3 py-1.5"
            />
            <input
              required
              type="date"
              value={supersedeForm.valid_from}
              onChange={(e) => setSupersedeForm((p) => ({ ...p, valid_from: e.target.value }))}
              className="w-full rounded-xl border border-[#1C201C]/15 bg-white px-3 py-1.5"
            />
            <select
              value={supersedeForm.source_id}
              onChange={(e) => setSupersedeForm((p) => ({ ...p, source_id: e.target.value }))}
              className="w-full rounded-xl border border-[#1C201C]/15 bg-white px-3 py-1.5"
            >
              {sources.map((src) => (
                <option key={src.source_id} value={src.source_id}>
                  {src.source_name}
                </option>
              ))}
            </select>
            <input
              required
              value={supersedeForm.reason}
              onChange={(e) => setSupersedeForm((p) => ({ ...p, reason: e.target.value }))}
              placeholder="Reason"
              className="w-full rounded-xl border border-[#1C201C]/15 bg-white px-3 py-1.5"
            />
            <button
              type="submit"
              disabled={actionBusy}
              className="mm-btn-primary w-full rounded-xl py-1.5 font-semibold"
            >
              Confirm Update
            </button>
          </form>
        )}

        {detailLoading ? (
          <p className="py-4 text-center text-[#6B726B]">Loading versions, dependencies, and history...</p>
        ) : (
          <>
            {/* 3. Associated Conflicts */}
            {conflicts.length > 0 && (
              <section className="space-y-2 rounded-xl border border-[#E76F51]/40 bg-orange-50 p-4">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 font-heading font-semibold text-[#9F361C]">
                    <ShieldAlert className="h-4 w-4 text-[#E76F51]" />
                    Associated Conflicts ({conflicts.length})
                  </span>
                  {onOpenConflict && (
                    <button
                      type="button"
                      onClick={() => onOpenConflict(conflicts[0].conflict_id)}
                      className="font-semibold text-[#625BF6] hover:underline"
                    >
                      Resolve in Conflicts →
                    </button>
                  )}
                </div>
                {conflicts.map((cnf) => (
                  <div key={cnf.conflict_id} className="rounded-lg bg-white p-2.5 text-[#1C201C]">
                    <div className="flex justify-between font-mono text-[11px]">
                      <span className="font-semibold text-[#625BF6]">{cnf.conflict_id}</span>
                      <span className="uppercase text-[#9F361C]">{cnf.status}</span>
                    </div>
                    <p className="mt-1 text-[#4B524B]">{cnf.description}</p>
                  </div>
                ))}
              </section>
            )}

            {/* 4. Previous Versions */}
            <section className="mm-card space-y-2.5 p-4">
              <div className="flex items-center gap-1.5 font-heading font-semibold text-[#1C201C]">
                <History className="h-4 w-4 text-[#625BF6]" />
                Version History ({versions.length})
              </div>
              <div className="space-y-1.5">
                {versions.map((ver) => (
                  <div
                    key={ver.memory_id}
                    className={`flex items-center justify-between rounded-xl border px-3 py-2 ${
                      ver.memory_id === memory.memory_id
                        ? 'border-[#625BF6]/35 bg-[#625BF6]/5'
                        : 'border-[#1C201C]/10 bg-[#F8F8F5]'
                    }`}
                  >
                    <div>
                      <span className="font-semibold text-[#1C201C]">
                        v{ver.version} · {ver.value}
                      </span>
                      <p className="font-mono text-[11px] text-[#6B726B]">
                        {ver.valid_from || '—'} → {ver.valid_until || 'Present'}
                      </p>
                    </div>
                    <MemoryStatusBadge status={ver.status} size="sm" />
                  </div>
                ))}
              </div>
            </section>

            {/* 5. Dependencies */}
            {(depDownstream.length > 0 || depUpstream.length > 0) && (
              <section className="mm-card space-y-2 p-4">
                <div className="flex items-center gap-1.5 font-heading font-semibold text-[#1C201C]">
                  <GitBranch className="h-4 w-4 text-[#625BF6]" />
                  Dependencies
                </div>
                <div className="flex flex-wrap gap-2">
                  {depUpstream.map((d) => (
                    <span
                      key={`up-${d.entity_id}`}
                      className="rounded-full border border-[#1C201C]/15 bg-[#F8F8F5] px-2.5 py-0.5 text-[11px]"
                    >
                      Depends on: <strong>{d.canonical_name}</strong>
                    </span>
                  ))}
                  {depDownstream.map((d) => (
                    <span
                      key={`down-${d.entity_id}-${d.depth}`}
                      className="rounded-full border border-[#625BF6]/25 bg-[#625BF6]/8 px-2.5 py-0.5 text-[11px] text-[#4338CA]"
                    >
                      Used by: <strong>{d.canonical_name}</strong> (hop {d.depth})
                    </span>
                  ))}
                </div>
              </section>
            )}

            {/* 6. Related Memories */}
            {relatedMemories.length > 0 && (
              <section className="mm-card space-y-2 p-4">
                <p className="font-heading font-semibold text-[#1C201C]">
                  Related Memories ({relatedMemories.length})
                </p>
                <div className="space-y-1.5">
                  {relatedMemories
                    .filter((r) => r.existing_memory_id !== memory.memory_id)
                    .slice(0, 4)
                    .map((r) => (
                      <div
                        key={r.existing_memory_id}
                        className="flex items-center justify-between rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] px-3 py-2"
                      >
                        <div>
                          <span className="font-medium text-[#1C201C]">
                            {r.existing_entity} · {formatPropertyLabel(r.existing_property)}:{' '}
                            {r.existing_value}
                          </span>
                          <p className="text-[11px] text-[#6B726B]">
                            {formatContextSummary(r.existing_context)}
                          </p>
                        </div>
                        <MemoryStatusBadge status={r.existing_status} size="sm" />
                      </div>
                    ))}
                </div>
              </section>
            )}

            {/* 7. Decision History & Events */}
            {(decisions.length > 0 || events.length > 0) && (
              <section className="mm-card space-y-2.5 p-4">
                <p className="font-heading font-semibold text-[#1C201C]">
                  Decision &amp; Audit History
                </p>
                {decisions.map((dec) => (
                  <div
                    key={dec.decision_id}
                    className="space-y-1 rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-3"
                  >
                    <div className="flex items-center justify-between">
                      <DecisionBadge
                        action={dec.selected_action || dec.recommended_action}
                        size="sm"
                      />
                      <span className="font-mono text-[10px] text-[#6B726B]">
                        {formatDateTime(dec.created_at)}
                      </span>
                    </div>
                    <p className="text-[#4B524B]">{dec.explanation}</p>
                  </div>
                ))}
                {events.slice(0, 5).map((ev) => (
                  <div
                    key={ev.event_id}
                    className="flex items-center justify-between rounded-lg border border-[#1C201C]/8 bg-[#F8F8F5] px-3 py-2"
                  >
                    <div>
                      <span className="font-mono text-[11px] font-semibold text-[#625BF6]">
                        {ev.action}
                      </span>
                      <p className="text-[11px] text-[#4B524B]">{ev.reason}</p>
                    </div>
                    <span className="font-mono text-[10px] text-[#6B726B]">
                      {formatDateTime(ev.timestamp)}
                    </span>
                  </div>
                ))}
              </section>
            )}
          </>
        )}
      </div>
    </Drawer>
  );
}
