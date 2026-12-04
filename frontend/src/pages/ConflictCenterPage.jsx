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
      <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-4 text-xs text-slate-500">
        {heading}: Memory details unavailable
      </div>
    );
  }
  const borderClass =
    tone === 'incoming' ? 'border-rose-500/25' : 'border-cyan-500/25';

  return (
    <div className={`rounded-xl border bg-slate-950/60 p-4 ${borderClass}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
          {heading} · <code className="text-cyan-300">{memory.memory_id}</code>
        </span>
        <MemoryStatusBadge status={memory.status} size="sm" />
      </div>

      <p className="mt-2 text-sm font-semibold text-white">
        {memory.entity} · {memory.property} ={' '}
        <span className="font-mono text-cyan-300">{memory.value}</span>
      </p>
      <p className="mt-1 text-xs text-slate-300">{memory.raw_text}</p>

      <div className="mt-3 space-y-1 border-t border-slate-800/80 pt-2.5 text-[11px] text-slate-400">
        <div className="flex items-center justify-between">
          <span>Source</span>
          <span className="inline-flex items-center gap-1 text-slate-200">
            <ShieldCheck className="h-3 w-3 text-cyan-400" aria-hidden="true" />
            {memory.source_name || memory.source_id} (
            {memory.source_verified ? 'Verified' : 'Unverified'})
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span>Context</span>
          <span className="text-purple-300">
            {formatContextSummary(memory.context)}
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span>Stored Confidence</span>
          <span className="font-mono text-slate-300">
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
          <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/35 bg-amber-500/15 px-3 py-1 text-xs font-medium text-amber-200">
            <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
            Phase 4 Conflict Reasoning
          </span>
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/decisions"
              className="rounded-xl border border-[#253247] bg-[#111d30] px-3.5 py-2 text-xs font-medium text-slate-200 hover:border-cyan-500/40"
            >
              Decision History →
            </Link>
            <button
              type="button"
              onClick={() => setShowCreate((v) => !v)}
              disabled={memories.length < 2}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-rose-500 to-amber-600 px-4 py-2 text-xs font-medium text-white shadow-lg shadow-rose-500/15 disabled:opacity-40"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              Register Manual Conflict
            </button>
          </div>
        }
      />

      <div className="flex items-start gap-3 rounded-xl border border-cyan-500/25 bg-[#0d1c2e] p-4 text-xs text-slate-300">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-cyan-400" aria-hidden="true" />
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
          className="space-y-4 rounded-2xl border border-rose-500/30 bg-[#0b1120]/95 p-5"
        >
          <h2 className="text-sm font-semibold text-white">
            Manually Register Contradiction
          </h2>
          {submitError && (
            <p className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-200">
              {submitError}
            </p>
          )}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <select
              value={form.existing_memory_id}
              onChange={(e) =>
                setForm((p) => ({ ...p, existing_memory_id: e.target.value }))
              }
              className="rounded-xl border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white"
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
              className="rounded-xl border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white"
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
              className="rounded-xl border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white"
            />
          </div>

          <input
            required
            value={form.description}
            onChange={(e) =>
              setForm((p) => ({ ...p, description: e.target.value }))
            }
            placeholder="Describe why these memories conflict..."
            className="w-full rounded-xl border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white"
          />

          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="flex items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={form.mark_incoming_disputed}
                onChange={(e) =>
                  setForm((p) => ({
                    ...p,
                    mark_incoming_disputed: e.target.checked,
                  }))
                }
              />
              Mark incoming memory status as disputed
            </label>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl bg-rose-600 px-4 py-2 text-xs font-medium text-white hover:bg-rose-500"
            >
              {submitting ? 'Registering...' : 'Save Conflict'}
            </button>
          </div>
        </form>
      )}

      {/* Filter */}
      <div className="flex items-center justify-between rounded-xl border border-slate-800/80 bg-[#0b1120]/90 px-4 py-3">
        <span className="text-xs text-slate-400">
          Showing {conflicts.length} manually registered conflicts
        </span>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-800 bg-slate-950 px-3 py-1.5 text-xs text-white"
        >
          <option value="">All Conflict Statuses</option>
          <option value="open">open</option>
          <option value="under_review">under_review</option>
          <option value="resolved">resolved</option>
          <option value="dismissed">dismissed</option>
        </select>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-xs text-rose-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="rounded-2xl border border-slate-800/80 bg-[#0b1120]/90 p-8 text-center text-sm text-slate-400">
          Loading conflicts from Neo4j...
        </div>
      ) : conflicts.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-800 bg-[#0b1120]/80 p-10 text-center">
          <ShieldAlert className="mx-auto h-8 w-8 text-slate-600" aria-hidden="true" />
          <p className="mt-3 text-sm font-medium text-slate-300">
            No conflicts registered
          </p>
          <p className="mt-1 text-xs text-slate-500">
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
              className={`space-y-4 rounded-2xl border bg-[#0b1120]/95 p-5 ${
                highlightedConflictId && highlightedConflictId === cnf.conflict_id
                  ? 'border-cyan-500/70 ring-1 ring-cyan-500/30'
                  : 'border-slate-800/80'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs text-cyan-300">
                    {cnf.conflict_id}
                  </span>
                  <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300">
                    {cnf.conflict_type}
                  </span>
                  <span
                    className={`rounded px-2 py-0.5 text-[11px] ${
                      cnf.registration_mode === 'auto'
                        ? 'bg-indigo-500/15 text-indigo-300'
                        : 'bg-purple-500/15 text-purple-300'
                    }`}
                  >
                    {cnf.registration_mode === 'auto'
                      ? 'Phase 4 Auto-Detected'
                      : 'Manual Registration'}
                  </span>
                </div>

                <div className="flex items-center gap-3">
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${getConflictStatusTheme(
                      cnf.status
                    )}`}
                  >
                    {cnf.status}
                  </span>
                  <span className="font-mono text-[11px] text-slate-500">
                    {formatDateTime(cnf.detected_at)}
                  </span>
                </div>
              </div>

              <p className="text-sm text-slate-300">{cnf.description}</p>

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
