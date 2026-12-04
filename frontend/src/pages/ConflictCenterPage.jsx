import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  Info,
  Plus,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import ConflictResolutionPanel from '../components/ConflictResolutionPanel';
import MemoryStatusBadge from '../components/MemoryStatusBadge';
import PageHeader from '../components/PageHeader';
import {
  fetchConflicts,
  fetchMemories,
  registerConflict,
} from '../services/memoryService';
import {
  formatContextSummary,
  formatDateTime,
  getConflictStatusTheme,
  sanitizeClientError,
} from '../utils/formatters';

function MemorySideCard({ heading, memory, tone }) {
  if (!memory) {
    return (
      <div className="rounded-xl border border-[#202420]/15 bg-[#EFEFE8] p-4 text-xs text-[#5C635C]">
        {heading}: Memory details unavailable
      </div>
    );
  }
  const isIncoming = tone === 'incoming';

  return (
    <div
      className={`rounded-xl border p-4 ${
        isIncoming
          ? 'border-[#E76F51]/50 bg-[#FDF0EC]'
          : 'border-[#202420]/25 bg-[#F7F7F2]'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
          {heading} ·{' '}
          <code className={isIncoming ? 'text-[#9F361C]' : 'text-[#625BF6]'}>
            {memory.memory_id}
          </code>
        </span>
        <MemoryStatusBadge status={memory.status} size="sm" />
      </div>

      <p className="mt-2 font-heading text-sm font-bold text-[#202420]">
        {memory.entity} · {memory.property} ={' '}
        <span className={`font-mono ${isIncoming ? 'text-[#9F361C]' : 'text-[#625BF6]'}`}>
          {memory.value}
        </span>
      </p>
      <p className="mt-1 text-xs text-[#3A3F3A]">{memory.raw_text}</p>

      <div className="mt-3 space-y-1 border-t border-[#202420]/10 pt-2.5 text-[11px] text-[#4C524C]">
        <div className="flex items-center justify-between">
          <span>Source</span>
          <span className="inline-flex items-center gap-1 font-medium text-[#202420]">
            <ShieldCheck className="h-3 w-3 text-[#625BF6]" aria-hidden="true" />
            {memory.source_name || memory.source_id} (
            {memory.source_verified ? 'Verified' : 'Unverified'})
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span>Context</span>
          <span className="font-mono font-semibold text-[#625BF6]">
            {formatContextSummary(memory.context)}
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span>Stored Confidence</span>
          <span className="font-mono font-semibold text-[#202420]">
            {memory.confidence !== null && memory.confidence !== undefined
              ? memory.confidence
              : 'null (Phase 4)'}
          </span>
        </div>
      </div>
    </div>
  );
}

export default function ConflictCenterPage({ systemState }) {
  const [searchParams] = useSearchParams();
  const highlightedConflictId = searchParams.get('conflict_id') || '';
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
      setError(
        sanitizeClientError(
          err,
          'Unable to load conflicts from Neo4j.'
        )
      );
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
    <div className="space-y-6">
      <PageHeader
        title="Conflict Center"
        subtitle="Inspect contradictory claims, compare side-by-side provenance, review Phase 4 recommendations, and resolve conflicts transactionally."
        badge={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#E76F51]/50 bg-[#E76F51]/15 px-3 py-1 text-xs font-bold text-[#9F361C]">
            <ShieldAlert className="h-3.5 w-3.5 text-[#E76F51]" aria-hidden="true" />
            Phase 4 Conflict Reasoning
          </span>
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/decisions"
              className="rounded-xl border border-[#202420]/20 bg-white px-3.5 py-2 text-xs font-semibold text-[#202420] hover:bg-[#EFEFE8]"
            >
              Decision History →
            </Link>
            <button
              type="button"
              onClick={() => setShowCreate((v) => !v)}
              disabled={memories.length < 2}
              className="inline-flex items-center gap-2 rounded-xl border border-[#202420] bg-[#E76F51] px-4 py-2 text-xs font-bold text-white shadow-[2px_2px_0px_0px_#202420] hover:bg-[#D85C3E] disabled:opacity-40"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              Register Manual Conflict
            </button>
          </div>
        }
      />

      <div className="flex items-start gap-3 rounded-2xl border border-[#625BF6]/30 bg-[#EEF0FF] p-4 text-xs text-[#202420]">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#625BF6]" aria-hidden="true" />
        <p>
          Compare <strong>existing authoritative records</strong> against{' '}
          <strong>conflicting claims</strong> side by side, trigger read-only{' '}
          <strong>Phase 4 AI evaluation</strong> for any conflict, and apply explicit
          resolution actions (<strong>UPDATE</strong>, <strong>REPLACE</strong>,{' '}
          <strong>REJECT</strong>, <strong>COEXIST</strong>, or <strong>MERGE</strong>) with
          full audit logging.
        </p>
      </div>

      {showCreate && (
        <form
          onSubmit={handleCreate}
          className="atlas-card-tactile space-y-4 border-[#E76F51] p-5"
        >
          <h2 className="font-heading text-sm font-bold text-[#202420]">
            Manually Register Contradiction
          </h2>
          {submitError && (
            <p className="rounded-xl border border-[#E76F51]/45 bg-[#E76F51]/12 p-3 text-xs font-medium text-[#8C2D15]">
              {submitError}
            </p>
          )}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <select
              value={form.existing_memory_id}
              onChange={(e) =>
                setForm((p) => ({ ...p, existing_memory_id: e.target.value }))
              }
              className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-2 text-xs text-[#202420]"
            >
              {memories.map((m) => (
                <option key={m.memory_id} value={m.memory_id}>
                  Existing: {m.memory_id} ({m.entity}: {m.property}={m.value})
                </option>
              ))}
            </select>

            <select
              value={form.incoming_memory_id}
              onChange={(e) =>
                setForm((p) => ({ ...p, incoming_memory_id: e.target.value }))
              }
              className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-2 text-xs text-[#202420]"
            >
              {memories.map((m) => (
                <option key={m.memory_id} value={m.memory_id}>
                  Conflicting: {m.memory_id} ({m.entity}: {m.property}={m.value})
                </option>
              ))}
            </select>

            <input
              value={form.conflict_type}
              onChange={(e) =>
                setForm((p) => ({ ...p, conflict_type: e.target.value }))
              }
              placeholder="Conflict type (contradiction)"
              className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-2 text-xs text-[#202420]"
            />
          </div>

          <input
            required
            value={form.description}
            onChange={(e) =>
              setForm((p) => ({ ...p, description: e.target.value }))
            }
            placeholder="Describe why these memories conflict..."
            className="w-full rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-2 text-xs text-[#202420]"
          />

          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="flex items-center gap-2 text-xs font-medium text-[#202420]">
              <input
                type="checkbox"
                checked={form.mark_incoming_disputed}
                onChange={(e) =>
                  setForm((p) => ({
                    ...p,
                    mark_incoming_disputed: e.target.checked,
                  }))
                }
                className="accent-[#E76F51]"
              />
              Mark incoming memory status as disputed
            </label>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl border border-[#202420] bg-[#E76F51] px-4 py-2 text-xs font-bold text-white hover:bg-[#D85C3E]"
            >
              {submitting ? 'Registering...' : 'Save Conflict'}
            </button>
          </div>
        </form>
      )}

      <div className="atlas-card flex flex-wrap items-center justify-between gap-2 px-4 py-3">
        <span className="font-mono text-xs font-semibold text-[#4C524C]">
          Showing {conflicts.length} registered conflicts
        </span>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-1.5 text-xs font-semibold text-[#202420]"
        >
          <option value="">All Conflict Statuses</option>
          <option value="open">open</option>
          <option value="under_review">under_review</option>
          <option value="resolved">resolved</option>
          <option value="dismissed">dismissed</option>
        </select>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 rounded-2xl border border-[#E76F51]/50 bg-[#E76F51]/12 p-4 text-xs text-[#8C2D15]">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E76F51]" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="atlas-card p-8 text-center text-sm text-[#5C635C]">
          Loading conflicts from Neo4j...
        </div>
      ) : conflicts.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[#202420]/25 bg-white/80 p-10 text-center">
          <ShieldAlert className="mx-auto h-8 w-8 text-[#E76F51]/60" aria-hidden="true" />
          <p className="mt-3 font-heading text-sm font-bold text-[#202420]">
            No conflicts registered
          </p>
          <p className="mt-1 text-xs text-[#5C635C]">
            Manually register a contradiction between two memories or load the sample
            dataset.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {conflicts.map((cnf) => (
            <article
              key={cnf.conflict_id}
              id={`conflict-${cnf.conflict_id}`}
              className={`atlas-card space-y-4 p-5 ${
                highlightedConflictId && highlightedConflictId === cnf.conflict_id
                  ? 'border-[#625BF6] ring-2 ring-[#625BF6]/30'
                  : ''
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs font-bold text-[#625BF6]">
                    {cnf.conflict_id}
                  </span>
                  <span className="rounded border border-[#202420]/15 bg-[#EFEFE8] px-2 py-0.5 font-mono text-[11px] font-semibold text-[#202420]">
                    {cnf.conflict_type}
                  </span>
                  <span
                    className={`rounded px-2 py-0.5 font-mono text-[11px] font-semibold ${
                      cnf.registration_mode === 'auto'
                        ? 'bg-[#625BF6]/12 text-[#3F37C9]'
                        : 'bg-[#E76F51]/12 text-[#9F361C]'
                    }`}
                  >
                    {cnf.registration_mode === 'auto'
                      ? 'Phase 4 Auto-Detected'
                      : 'Manual Registration'}
                  </span>
                </div>

                <div className="flex items-center gap-3">
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-xs ${getConflictStatusTheme(
                      cnf.status
                    )}`}
                  >
                    {cnf.status}
                  </span>
                  <span className="font-mono text-[11px] text-[#5C635C]">
                    {formatDateTime(cnf.detected_at)}
                  </span>
                </div>
              </div>

              <p className="text-sm font-medium text-[#202420]">{cnf.description}</p>

              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <MemorySideCard
                  heading="Existing Memory"
                  memory={cnf.existing_memory}
                  tone="existing"
                />
                <MemorySideCard
                  heading="Conflicting Memory"
                  memory={cnf.incoming_memory}
                  tone="incoming"
                />
              </div>

              <ConflictResolutionPanel conflict={cnf} onResolved={loadData} />
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
