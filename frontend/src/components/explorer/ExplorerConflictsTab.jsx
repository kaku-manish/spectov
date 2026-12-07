import { useCallback, useEffect, useState } from 'react';
import { AlertCircle, Plus, ShieldAlert, ShieldCheck } from 'lucide-react';
import ConflictResolutionPanel from '../ConflictResolutionPanel';
import MemoryStatusBadge from '../MemoryStatusBadge';
import EmptyState from '../common/EmptyState';
import {
  fetchConflicts,
  fetchMemories,
  registerConflict,
} from '../../services/memoryService';
import {
  formatContextSummary,
  formatDateTime,
  formatPropertyLabel,
  getConflictStatusTheme,
  sanitizeClientError,
} from '../../utils/formatters';

function MemorySideCard({ heading, memory, tone }) {
  if (!memory) {
    return (
      <div className="rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-4 text-xs text-[#6B726B]">
        {heading}: Details unavailable
      </div>
    );
  }
  const isIncoming = tone === 'incoming';

  return (
    <div
      className={`rounded-xl border p-4 ${
        isIncoming
          ? 'border-[#E76F51]/35 bg-orange-50/70'
          : 'border-[#1C201C]/12 bg-[#F8F8F5]'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
          {heading}
        </span>
        <MemoryStatusBadge status={memory.status} size="sm" />
      </div>

      <p className="mt-2 font-heading text-sm font-bold text-[#1C201C]">
        {memory.entity} · {formatPropertyLabel(memory.property)}:{' '}
        <span className={isIncoming ? 'text-[#9F361C]' : 'text-[#625BF6]'}>
          {memory.value}
        </span>
      </p>
      <p className="mt-1 text-xs text-[#4B524B]">{memory.raw_text}</p>

      <div className="mt-3 space-y-1 border-t border-[#1C201C]/10 pt-2.5 text-xs text-[#4B524B]">
        <div className="flex items-center justify-between">
          <span>Source</span>
          <span className="inline-flex items-center gap-1 font-medium text-[#1C201C]">
            <ShieldCheck className="h-3 w-3 text-[#625BF6]" aria-hidden="true" />
            {memory.source_name || memory.source_id} (
            {memory.source_verified ? 'Verified' : 'Unverified'})
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span>Context</span>
          <span className="font-medium text-[#4338CA]">
            {formatContextSummary(memory.context)}
          </span>
        </div>
      </div>
    </div>
  );
}

export default function ExplorerConflictsTab({
  highlightedConflictId = '',
  systemState,
}) {
  const [conflicts, setConflicts] = useState([]);
  const [memories, setMemories] = useState([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({
    existing_memory_id: '',
    incoming_memory_id: '',
    conflict_type: 'contradiction',
    description: '',
    mark_incoming_disputed: true,
  });
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [confRes, memRes] = await Promise.all([
        fetchConflicts({ status: statusFilter }),
        fetchMemories({ limit: 100 }),
      ]);
      setConflicts(confRes.items || []);
      const memItems = memRes.items || [];
      setMemories(memItems);
      if (memItems.length >= 2) {
        setForm((prev) => ({
          ...prev,
          existing_memory_id: prev.existing_memory_id || memItems[0].memory_id,
          incoming_memory_id: prev.incoming_memory_id || memItems[1].memory_id,
        }));
      }
    } catch (err) {
      setConflicts([]);
      setError(sanitizeClientError(err, 'Unable to load conflicts from database.'));
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function handleCreate(e) {
    e.preventDefault();
    setSubmitError(null);
    if (form.existing_memory_id === form.incoming_memory_id) {
      setSubmitError('Existing and conflicting memory IDs must be different.');
      return;
    }
    setSubmitting(true);
    try {
      await registerConflict({
        existing_memory_id: form.existing_memory_id,
        incoming_memory_id: form.incoming_memory_id,
        conflict_type: form.conflict_type,
        description: form.description.trim(),
        mark_incoming_disputed: form.mark_incoming_disputed,
      });
      setShowCreate(false);
      setForm((p) => ({ ...p, description: '' }));
      await Promise.all([loadData(), systemState?.refreshDashboard?.()]);
    } catch (err) {
      setSubmitError(sanitizeClientError(err, 'Failed to register conflict.'));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="mm-card flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-[#4B524B]">
            Showing <strong>{conflicts.length}</strong> conflict(s)
          </span>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter conflict status"
            className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-1.5 text-xs font-medium text-[#1C201C]"
          >
            <option value="">All Statuses</option>
            <option value="open">Open</option>
            <option value="under_review">Under Review</option>
            <option value="resolved">Resolved</option>
            <option value="dismissed">Dismissed</option>
          </select>
        </div>

        <button
          type="button"
          onClick={() => setShowCreate((v) => !v)}
          disabled={memories.length < 2}
          className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-3.5 py-1.5 text-xs font-semibold disabled:opacity-45"
        >
          <Plus className="h-3.5 w-3.5 text-[#E76F51]" aria-hidden="true" />
          Flag Conflict
        </button>
      </div>

      {showCreate && (
        <form onSubmit={handleCreate} className="mm-card space-y-3 border-[#E76F51]/40 p-5">
          <h3 className="font-heading text-sm font-bold text-[#1C201C]">
            Flag Contradiction Between Two Memories
          </h3>
          {submitError && (
            <p className="rounded-xl border border-[#E76F51]/40 bg-orange-50 p-2.5 text-xs text-[#9F361C]">
              {submitError}
            </p>
          )}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <select
              value={form.existing_memory_id}
              onChange={(e) =>
                setForm((p) => ({ ...p, existing_memory_id: e.target.value }))
              }
              className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-xs"
            >
              {memories.map((m) => (
                <option key={m.memory_id} value={m.memory_id}>
                  Existing: {m.entity} ({m.property}={m.value})
                </option>
              ))}
            </select>
            <select
              value={form.incoming_memory_id}
              onChange={(e) =>
                setForm((p) => ({ ...p, incoming_memory_id: e.target.value }))
              }
              className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-xs"
            >
              {memories.map((m) => (
                <option key={m.memory_id} value={m.memory_id}>
                  Conflicting: {m.entity} ({m.property}={m.value})
                </option>
              ))}
            </select>
            <input
              value={form.conflict_type}
              onChange={(e) => setForm((p) => ({ ...p, conflict_type: e.target.value }))}
              placeholder="Conflict type"
              className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-xs"
            />
          </div>
          <input
            required
            value={form.description}
            onChange={(e) => setForm((p) => ({ ...p, description: e.target.value }))}
            placeholder="Describe why these memories conflict..."
            className="w-full rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-xs"
          />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="flex items-center gap-2 text-xs text-[#1C201C]">
              <input
                type="checkbox"
                checked={form.mark_incoming_disputed}
                onChange={(e) =>
                  setForm((p) => ({ ...p, mark_incoming_disputed: e.target.checked }))
                }
                className="accent-[#E76F51]"
              />
              Mark incoming memory as Disputed
            </label>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl bg-[#E76F51] px-4 py-2 text-xs font-semibold text-white hover:bg-[#d85c3e]"
            >
              {submitting ? 'Saving...' : 'Save Conflict'}
            </button>
          </div>
        </form>
      )}

      {error && (
        <div className="flex items-start gap-2.5 rounded-xl border border-[#E76F51]/40 bg-orange-50 p-4 text-xs text-[#9F361C]">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E76F51]" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="mm-card p-8 text-center text-sm text-[#6B726B]">
          Loading conflicts...
        </div>
      ) : conflicts.length === 0 ? (
        <EmptyState
          icon={ShieldAlert}
          title="No conflicts found"
          description="When contradictory claims arrive, MemoryMesh preserves authoritative records and tracks conflicts here."
        />
      ) : (
        <div className="space-y-4">
          {conflicts.map((cnf) => (
            <article
              key={cnf.conflict_id}
              id={`conflict-${cnf.conflict_id}`}
              className={`mm-card space-y-4 p-5 ${
                highlightedConflictId && highlightedConflictId === cnf.conflict_id
                  ? 'border-[#625BF6] ring-2 ring-[#625BF6]/20'
                  : ''
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs font-semibold text-[#625BF6]">
                    {cnf.conflict_id}
                  </span>
                  <span className="rounded-md bg-[#F2F2ED] px-2 py-0.5 text-[11px] font-medium text-[#4B524B]">
                    {String(cnf.conflict_type || 'contradiction').replace(/_/g, ' ')}
                  </span>
                </div>

                <div className="flex items-center gap-3">
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-xs capitalize ${getConflictStatusTheme(
                      cnf.status
                    )}`}
                  >
                    {String(cnf.status).replace(/_/g, ' ')}
                  </span>
                  <span className="font-mono text-[11px] text-[#6B726B]">
                    {formatDateTime(cnf.detected_at)}
                  </span>
                </div>
              </div>

              <p className="text-sm font-medium text-[#1C201C]">{cnf.description}</p>

              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <MemorySideCard
                  heading="Existing Memory"
                  memory={cnf.existing_memory}
                  tone="existing"
                />
                <MemorySideCard
                  heading="Conflicting Claim"
                  memory={cnf.incoming_memory}
                  tone="incoming"
                />
              </div>

              <ConflictResolutionPanel
                conflict={cnf}
                onResolved={async () => {
                  await Promise.all([loadData(), systemState?.refreshDashboard?.()]);
                }}
              />
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
