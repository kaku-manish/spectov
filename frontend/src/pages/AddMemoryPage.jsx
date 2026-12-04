import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Database,
  GitBranch,
  Info,
  Loader2,
  Plus,
  PlusCircle,
  RotateCcw,
  Save,
  Sparkles,
  Trash2,
} from 'lucide-react';
import FactDecisionPanel from '../components/FactDecisionPanel';
import MemoryStatusBadge from '../components/MemoryStatusBadge';
import PageHeader from '../components/PageHeader';
import RelatedMemoryComparison from '../components/RelatedMemoryComparison';
import { useToast } from '../components/common/ToastContext';
import {
  analyzeMemory,
  confirmMemoryAnalysis,
  createMemory,
  createSource,
  fetchEntities,
  fetchSources,
} from '../services/memoryService';
import { formatContextSummary, sanitizeClientError } from '../utils/formatters';

const DATA_TYPES = ['string', 'number', 'boolean', 'date', 'json', 'list'];
const MEMORY_STATUSES = [
  'current',
  'historical',
  'disputed',
  'pending_review',
  'scheduled',
  'rejected',
];
const SOURCE_CATEGORIES = [
  'Official database',
  'Deployment log',
  'Verified API',
  'Internal documentation',
  'Authenticated user',
  'User statement',
  'Unverified source',
];
const AI_EXAMPLES = [
  'Server A migrated from Python 3.10 to Python 3.12 in production on June 1, 2026.',
  'Server A uses Python 3.12 in production and PostgreSQL 16 for its database. Application X depends on Server A.',
  'Alice prefers Python for data engineering and Java for Android development.',
  'I think Server A might use Python 3.11.',
];

function makeIdempotencyKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `req-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export default function AddMemoryPage({ systemState }) {
  const [mode, setMode] = useState('ai'); // 'ai' (default) | 'manual'
  const [sources, setSources] = useState([]);
  const [entities, setEntities] = useState([]);
  const [loadingRefs, setLoadingRefs] = useState(true);
  const [refsError, setRefsError] = useState(null);

  // Quick source creator state
  const [showSourceForm, setShowSourceForm] = useState(false);
  const [sourceForm, setSourceForm] = useState({
    source_name: '',
    source_type: 'User statement',
    reliability_score: '0.75',
    verified: false,
    description: '',
  });
  const [sourceSubmitting, setSourceSubmitting] = useState(false);
  const [sourceError, setSourceError] = useState(null);

  // AI Mode State
  const [aiInput, setAiInput] = useState('');
  const [aiSourceId, setAiSourceId] = useState('');
  const [aiEffectiveDate, setAiEffectiveDate] = useState('');
  const [aiContextRows, setAiContextRows] = useState([]);
  const [analyzing, setAnalyzing] = useState(false);
  const [analyzeError, setAnalyzeError] = useState(null);
  const [analysisPreview, setAnalysisPreview] = useState(null);
  const [editableFacts, setEditableFacts] = useState([]);
  const [editableRels, setEditableRels] = useState([]);
  const [confirming, setConfirming] = useState(false);
  const [confirmError, setConfirmError] = useState(null);
  const [confirmResult, setConfirmResult] = useState(null);
  const [idempotencyKey, setIdempotencyKey] = useState('');

  // Manual Mode State (Phase 2)
  const [form, setForm] = useState({
    raw_text: '',
    entity: '',
    entity_type: 'infrastructure',
    property: '',
    value: '',
    data_type: 'string',
    source_id: '',
    valid_from: '',
    valid_until: '',
    status: 'current',
    tags: '',
  });
  const [contextRows, setContextRows] = useState([
    { key: 'environment', value: 'production' },
  ]);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState(null);
  const [savedMemory, setSavedMemory] = useState(null);

  async function loadReferences() {
    setLoadingRefs(true);
    setRefsError(null);
    try {
      const [srcRes, entRes] = await Promise.all([
        fetchSources(),
        fetchEntities({ limit: 100 }),
      ]);
      const srcItems = srcRes.items || [];
      setSources(srcItems);
      setEntities(entRes.items || []);
      if (srcItems.length > 0) {
        setForm((prev) => ({
          ...prev,
          source_id: prev.source_id || srcItems[0].source_id,
        }));
        setAiSourceId((prev) => prev || srcItems[0].source_id);
      }
    } catch (err) {
      setRefsError(
        sanitizeClientError(
          err,
          'Unable to load sources and entities. Check Neo4j connectivity.'
        )
      );
    } finally {
      setLoadingRefs(false);
    }
  }

  useEffect(() => {
    loadReferences();
  }, []);

  async function handleCreateSource(e) {
    e.preventDefault();
    setSourceSubmitting(true);
    setSourceError(null);
    try {
      const created = await createSource({
        source_name: sourceForm.source_name.trim(),
        source_type: sourceForm.source_type,
        reliability_score:
          sourceForm.reliability_score !== ''
            ? Number(sourceForm.reliability_score)
            : null,
        verified: Boolean(sourceForm.verified),
        description: sourceForm.description.trim() || null,
      });
      setSources((prev) => [...prev, created]);
      setForm((prev) => ({ ...prev, source_id: created.source_id }));
      setAiSourceId(created.source_id);
      setShowSourceForm(false);
      setSourceForm({
        source_name: '',
        source_type: 'User statement',
        reliability_score: '0.75',
        verified: false,
        description: '',
      });
      await systemState?.refreshDashboard?.();
    } catch (err) {
      setSourceError(sanitizeClientError(err, 'Failed to register source.'));
    } finally {
      setSourceSubmitting(false);
    }
  }

  function buildContextObject(rows) {
    const obj = {};
    for (const row of rows) {
      const k = row.key.trim();
      const v = row.value.trim();
      if (k && v) {
        obj[k] = v;
      }
    }
    return obj;
  }

  async function handleAnalyze(e) {
    e.preventDefault();
    setAnalyzeError(null);
    setConfirmError(null);
    setConfirmResult(null);
    setAnalysisPreview(null);
    setAnalyzing(true);

    try {
      const optionalCtx = buildContextObject(aiContextRows);
      const preview = await analyzeMemory({
        text: aiInput.trim(),
        source_id: aiSourceId,
        context: Object.keys(optionalCtx).length > 0 ? optionalCtx : null,
        effective_date: aiEffectiveDate || null,
      });
      setAnalysisPreview(preview);
      setIdempotencyKey(makeIdempotencyKey());
      setEditableFacts(
        (preview.fact_analyses || []).map((item) => {
          const f = item.fact;
          const res = item.entity_resolution;
          const dec = item.decision || null;
          return {
            selected: true,
            fact_id: f.fact_id,
            entity: res?.canonical_entity || f.entity || '',
            entity_id: res?.entity_id || null,
            entity_type: f.entity_type || 'concept',
            property: f.property || '',
            value: f.value || '',
            data_type: f.data_type || 'string',
            previous_value: f.previous_value || null,
            contextJson: JSON.stringify(f.context || {}),
            valid_from: f.valid_from || '',
            valid_until: f.valid_until || '',
            temporal_expression: f.temporal_expression || null,
            temporal_precision: f.temporal_precision || 'none',
            assertion_type: f.assertion_type || 'affirmed',
            raw_text: f.raw_text || aiInput.trim(),
            status: f.assertion_type === 'scheduled' ? 'scheduled' : 'pending_review',
            missing_fields: f.missing_fields || [],
            ambiguities: f.ambiguities || [],
            resolution: res,
            related_memories: item.related_memories || [],
            decision: dec,
            decision_id: dec?.decision_id || null,
            apply_decision: Boolean(dec),
            selected_action: dec?.recommended_action || null,
            target_memory_id: dec?.matched_memory_ids?.[0] || null,
            confirm_replace: false,
            decision_reason: '',
            register_alias:
              res?.match_type === 'new_entity' || !res?.entity_id ? null : f.entity,
          };
        })
      );
      setEditableRels(
        (preview.extracted_relationships || []).map((rel, idx) => ({
          ...rel,
          rel_key: `${rel.source_entity}-${rel.target_entity}-${idx}`,
          selected: true,
        }))
      );
      await systemState?.refreshDashboard?.();
    } catch (err) {
      setAnalyzeError(
        sanitizeClientError(
          err,
          'AI analysis failed. Check Gemini configuration or switch to Manual Structured Entry.'
        )
      );
    } finally {
      setAnalyzing(false);
    }
  }

  function handleResetAi() {
    setAiInput('');
    setAiEffectiveDate('');
    setAiContextRows([]);
    setAnalysisPreview(null);
    setEditableFacts([]);
    setEditableRels([]);
    setAnalyzeError(null);
    setConfirmError(null);
    setConfirmResult(null);
  }

  function updateFactField(index, field, val) {
    setEditableFacts((prev) =>
      prev.map((item, idx) => (idx === index ? { ...item, [field]: val } : item))
    );
  }

  function handleSelectEntityCandidate(index, candidateId) {
    setEditableFacts((prev) =>
      prev.map((item, idx) => {
        if (idx !== index) return item;
        if (!candidateId) {
          return {
            ...item,
            entity_id: null,
            register_alias: null,
          };
        }
        const cand = (item.resolution?.candidates || []).find(
          (c) => c.entity_id === candidateId
        );
        return {
          ...item,
          entity_id: candidateId,
          entity: cand ? cand.canonical_name : item.entity,
          entity_type: cand ? cand.entity_type : item.entity_type,
        };
      })
    );
  }

  async function handleConfirmAndSave() {
    if (!analysisPreview) return;
    setConfirmError(null);
    setConfirming(true);

    try {
      const selectedFacts = editableFacts
        .filter((f) => f.selected)
        .map((f) => {
          let parsedCtx = {};
          try {
            parsedCtx = f.contextJson?.trim() ? JSON.parse(f.contextJson) : {};
          } catch {
            throw new Error(
              `Invalid JSON context on fact '${f.property || f.fact_id}'.`
            );
          }
          if (!f.entity.trim() || !f.property.trim() || !String(f.value).trim()) {
            throw new Error(
              'Every selected fact must include entity, property, and value before saving.'
            );
          }
          return {
            fact_id: f.fact_id,
            entity_id: f.entity_id,
            entity: f.entity.trim(),
            entity_type: f.entity_type.trim() || 'concept',
            property: f.property.trim(),
            value: String(f.value).trim(),
            data_type: f.data_type || 'string',
            previous_value: f.previous_value,
            context: parsedCtx,
            valid_from: f.valid_from.trim() || null,
            valid_until: f.valid_until.trim() || null,
            temporal_expression: f.temporal_expression,
            temporal_precision: f.temporal_precision,
            assertion_type: f.assertion_type,
            raw_text: f.raw_text.trim(),
            status: f.status || 'pending_review',
            tags: ['ai_extracted'],
            decision_id: f.decision_id || null,
            selected_action: f.apply_decision ? f.selected_action : null,
            target_memory_id: f.target_memory_id || null,
            apply_decision: Boolean(f.apply_decision),
            confirm_replace: Boolean(f.confirm_replace),
            decision_reason: f.decision_reason || null,
            actor: 'user',
            register_alias:
              f.entity_id && f.register_alias && f.register_alias !== f.entity
                ? f.register_alias
                : null,
          };
        });

      const selectedRels = editableRels
        .filter((r) => r.selected)
        .map((r) => ({
          source_entity: r.source_entity,
          relationship_type: r.relationship_type,
          target_entity: r.target_entity,
        }));

      if (selectedFacts.length === 0 && selectedRels.length === 0) {
        throw new Error('Select at least one extracted fact or relationship to save.');
      }

      const res = await confirmMemoryAnalysis({
        analysis_id: analysisPreview.analysis_id,
        idempotency_key: idempotencyKey || makeIdempotencyKey(),
        source_id: aiSourceId,
        facts: selectedFacts,
        relationships: selectedRels,
      });

      setConfirmResult(res);
      setAnalysisPreview(null);
      setEditableFacts([]);
      setEditableRels([]);
      await Promise.all([loadReferences(), systemState?.refreshDashboard?.()]);
    } catch (err) {
      setConfirmError(
        err?.message && !err?.response
          ? err.message
          : sanitizeClientError(err, 'Failed to confirm and store extracted memories.')
      );
    } finally {
      setConfirming(false);
    }
  }

  // Manual Form Handlers (Phase 2 preserved)
  function updateField(name, value) {
    setForm((prev) => ({ ...prev, [name]: value }));
  }

  async function handleManualSubmit(e) {
    e.preventDefault();
    setSubmitError(null);
    setSavedMemory(null);

    if (form.valid_from && form.valid_until && form.valid_until <= form.valid_from) {
      setSubmitError('Valid Until must occur strictly after Valid From.');
      return;
    }

    const contextObj = buildContextObject(contextRows);
    const tags = form.tags
      .split(',')
      .map((t) => t.trim())
      .filter(Boolean);

    setSubmitting(true);
    try {
      const created = await createMemory({
        entity: form.entity.trim(),
        entity_type: form.entity_type.trim() || 'concept',
        property: form.property.trim(),
        value: form.value.trim(),
        data_type: form.data_type,
        context: contextObj,
        raw_text: form.raw_text.trim(),
        source_id: form.source_id,
        valid_from: form.valid_from || null,
        valid_until: form.valid_until || null,
        status: form.status,
        tags,
      });
      setSavedMemory(created);
      await Promise.all([loadReferences(), systemState?.refreshDashboard?.()]);
    } catch (err) {
      setSubmitError(sanitizeClientError(err, 'Failed to persist memory record.'));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Add Memory"
        subtitle="Extract structured factual candidates from natural language via Gemini or enter structured records manually."
        badge={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-2.5 py-0.5 text-xs font-medium text-cyan-300">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            AI Extraction &amp; Reasoning
          </span>
        }
        actions={
          <div className="inline-flex rounded-xl border border-slate-800 bg-slate-950 p-1">
            <button
              type="button"
              onClick={() => setMode('ai')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                mode === 'ai'
                  ? 'bg-gradient-to-r from-cyan-500/25 to-blue-500/25 text-cyan-200 border border-cyan-500/30'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              AI Natural Language
            </button>
            <button
              type="button"
              onClick={() => setMode('manual')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                mode === 'manual'
                  ? 'bg-slate-800 text-white'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              <PlusCircle className="h-3.5 w-3.5" aria-hidden="true" />
              Manual Structured
            </button>
          </div>
        }
      />

      {refsError && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-xs text-amber-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" aria-hidden="true" />
          <div>
            <p className="font-medium">Database reference lookup warning</p>
            <p className="mt-0.5 text-amber-200/80">{refsError}</p>
          </div>
        </div>
      )}

      {showSourceForm && (
        <form
          onSubmit={handleCreateSource}
          className="space-y-3 rounded-2xl border border-cyan-500/30 bg-[#0b1120]/95 p-5"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">
              Register Provenance Source
            </h2>
            <button
              type="button"
              onClick={() => setShowSourceForm(false)}
              className="text-xs text-slate-400 hover:text-white"
            >
              Close
            </button>
          </div>
          {sourceError && (
            <p className="rounded-lg border border-red-500/30 bg-red-500/10 p-2.5 text-xs text-red-200">
              {sourceError}
            </p>
          )}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
            <input
              required
              value={sourceForm.source_name}
              onChange={(e) =>
                setSourceForm((p) => ({ ...p, source_name: e.target.value }))
              }
              placeholder="Source name (e.g., Operator Input)"
              className="rounded-xl border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white"
            />
            <select
              value={sourceForm.source_type}
              onChange={(e) =>
                setSourceForm((p) => ({ ...p, source_type: e.target.value }))
              }
              className="rounded-xl border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white"
            >
              {SOURCE_CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
            <input
              type="number"
              step="0.01"
              min="0"
              max="1"
              value={sourceForm.reliability_score}
              onChange={(e) =>
                setSourceForm((p) => ({ ...p, reliability_score: e.target.value }))
              }
              placeholder="Reliability (0-1)"
              className="rounded-xl border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white"
            />
            <div className="flex items-center justify-between gap-3">
              <label className="flex items-center gap-2 text-xs text-slate-300">
                <input
                  type="checkbox"
                  checked={sourceForm.verified}
                  onChange={(e) =>
                    setSourceForm((p) => ({ ...p, verified: e.target.checked }))
                  }
                />
                Verified
              </label>
              <button
                type="submit"
                disabled={sourceSubmitting}
                className="rounded-xl bg-cyan-600 px-4 py-2 text-xs font-medium text-white hover:bg-cyan-500"
              >
                {sourceSubmitting ? 'Saving...' : 'Create Source'}
              </button>
            </div>
          </div>
        </form>
      )}

      {mode === 'ai' ? (
        <div className="space-y-4">
          {/* Phase 6 Three-Stage Ingestion Workflow Stepper */}
          <div className="grid grid-cols-1 gap-2 rounded-xl border border-[#253247] bg-[#111d30] p-3 text-xs sm:grid-cols-3">
            {[
              {
                num: 1,
                label: 'Stage 1: Natural-Language Input',
                active: !analysisPreview && !confirmResult,
                done: Boolean(analysisPreview || confirmResult),
              },
              {
                num: 2,
                label: 'Stage 2: Reasoning & Conflict Preview',
                active: Boolean(analysisPreview && !confirmResult),
                done: Boolean(confirmResult),
              },
              {
                num: 3,
                label: 'Stage 3: Confirmation & Sync',
                active: Boolean(confirmResult),
                done: Boolean(confirmResult),
              },
            ].map((st) => (
              <div
                key={st.num}
                className={`flex items-center gap-2 rounded-lg border px-3 py-2 ${
                  st.active
                    ? 'border-cyan-500/45 bg-cyan-500/12 text-cyan-200'
                    : st.done
                    ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200'
                    : 'border-[#253247] bg-[#080f1e]/60 text-slate-400'
                }`}
              >
                <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-slate-900 font-mono text-[11px] font-semibold">
                  {st.num}
                </span>
                <span className="truncate font-medium">{st.label}</span>
              </div>
            ))}
          </div>

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
          {/* LEFT: Natural-Language Input */}
          <form
            onSubmit={handleAnalyze}
            className="space-y-4 rounded-2xl border border-slate-800/80 bg-[#0b1120]/95 p-6 xl:col-span-5"
          >
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">
                Natural-Language Statement
              </h2>
              <button
                type="button"
                onClick={() => setShowSourceForm((v) => !v)}
                className="inline-flex items-center gap-1 text-xs font-medium text-cyan-400 hover:text-cyan-300"
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                New Source
              </button>
            </div>

            <div>
              <textarea
                required
                rows={5}
                value={aiInput}
                onChange={(e) => setAiInput(e.target.value)}
                placeholder="e.g., Server A migrated from Python 3.10 to Python 3.12 in production on June 1, 2026."
                className="w-full rounded-xl border border-slate-800 bg-slate-950/90 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
              />
              <div className="mt-2 flex flex-wrap gap-1.5">
                {AI_EXAMPLES.map((sample, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => setAiInput(sample)}
                    className="rounded-lg border border-slate-800 bg-slate-900/80 px-2 py-1 text-[11px] text-slate-400 hover:border-cyan-500/40 hover:text-cyan-200"
                  >
                    Example {idx + 1}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">
                Source Selection <span className="text-rose-400">*</span>
              </label>
              <select
                required
                value={aiSourceId}
                onChange={(e) => setAiSourceId(e.target.value)}
                disabled={loadingRefs || sources.length === 0}
                className="w-full rounded-xl border border-slate-800 bg-slate-950/90 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
              >
                {sources.length === 0 ? (
                  <option value="">No sources registered — create one above</option>
                ) : (
                  sources.map((src) => (
                    <option key={src.source_id} value={src.source_id}>
                      {src.source_name} ({src.source_type} ·{' '}
                      {src.verified ? 'Verified' : 'Unverified'})
                    </option>
                  ))
                )}
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">
                Optional Effective / Reference Date
              </label>
              <input
                type="date"
                value={aiEffectiveDate}
                onChange={(e) => setAiEffectiveDate(e.target.value)}
                className="w-full rounded-xl border border-slate-800 bg-slate-950/90 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
              />
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <label className="text-xs font-medium text-slate-300">
                  Optional Context (leave empty if unspecified)
                </label>
                <button
                  type="button"
                  onClick={() =>
                    setAiContextRows((p) => [...p, { key: '', value: '' }])
                  }
                  className="inline-flex items-center gap-1 text-xs text-cyan-400 hover:text-cyan-300"
                >
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  Add Context
                </button>
              </div>
              {aiContextRows.map((row, index) => (
                <div key={index} className="flex items-center gap-2">
                  <input
                    value={row.key}
                    onChange={(e) =>
                      setAiContextRows((p) =>
                        p.map((r, i) =>
                          i === index ? { ...r, key: e.target.value } : r
                        )
                      )
                    }
                    placeholder="key"
                    className="w-1/2 rounded-xl border border-slate-800 bg-slate-950 px-3 py-1.5 text-xs text-white"
                  />
                  <input
                    value={row.value}
                    onChange={(e) =>
                      setAiContextRows((p) =>
                        p.map((r, i) =>
                          i === index ? { ...r, value: e.target.value } : r
                        )
                      )
                    }
                    placeholder="value"
                    className="w-1/2 rounded-xl border border-slate-800 bg-slate-950 px-3 py-1.5 text-xs text-white"
                  />
                  <button
                    type="button"
                    onClick={() =>
                      setAiContextRows((p) => p.filter((_, i) => i !== index))
                    }
                    className="rounded-lg border border-slate-800 p-1.5 text-slate-400 hover:text-rose-400"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </div>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-3 border-t border-slate-800/80 pt-4">
              <button
                type="submit"
                disabled={analyzing || !aiSourceId || !aiInput.trim()}
                className="inline-flex flex-1 items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-2.5 text-sm font-medium text-white shadow-lg shadow-cyan-500/15 transition hover:from-cyan-400 hover:to-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {analyzing ? (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                ) : (
                  <Sparkles className="h-4 w-4" aria-hidden="true" />
                )}
                {analyzing ? 'Analyzing with Gemini...' : 'Analyze Memory'}
              </button>

              <button
                type="button"
                onClick={handleResetAi}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2.5 text-xs font-medium text-slate-300 hover:text-white"
              >
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                Reset
              </button>
            </div>

            <div className="flex items-start gap-2 rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-[11px] text-slate-400">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-cyan-400" aria-hidden="true" />
              <span>
                Analysis is strictly read-only. Extracted memories save as{' '}
                <code className="text-amber-300">pending_review</code> only after you
                confirm.
              </span>
            </div>
          </form>

          {/* RIGHT: AI Extraction Preview, Entity Resolution & Related Memories */}
          <section className="space-y-4 rounded-2xl border border-slate-800/80 bg-[#0b1120]/95 p-6 xl:col-span-7">
            <h2 className="text-sm font-semibold text-white">
              AI Extraction Preview & Semantic Matching
            </h2>

            {analyzeError && (
              <div className="space-y-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-xs text-rose-200">
                <div className="flex items-start gap-2">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" aria-hidden="true" />
                  <span>{analyzeError}</span>
                </div>
                <button
                  type="button"
                  onClick={() => setMode('manual')}
                  className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-cyan-300 hover:border-cyan-500/40"
                >
                  Switch to Manual Structured Entry →
                </button>
              </div>
            )}

            {confirmError && (
              <div className="flex items-start gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-3.5 text-xs text-red-200">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" aria-hidden="true" />
                <span>{confirmError}</span>
              </div>
            )}

            {confirmResult && (
              <div className="space-y-3 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-4 text-xs">
                <div className="flex items-center gap-2 font-semibold text-emerald-300">
                  <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>
                    Saved {confirmResult.stored_memories.length} memory record(s) and{' '}
                    {confirmResult.stored_relationships.length} relationship(s).
                  </span>
                </div>
                <div className="space-y-1.5">
                  {confirmResult.stored_memories.map((m) => (
                    <div
                      key={m.memory_id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-950/70 px-3 py-2"
                    >
                      <span className="font-mono text-cyan-300">
                        {m.memory_id} · {m.entity} ({m.property} = {m.value})
                      </span>
                      <div className="flex items-center gap-2">
                        <MemoryStatusBadge status={m.status} size="sm" />
                        <span className="font-mono text-[11px] text-slate-400">
                          vector: {m.vector_status}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
                <div className="flex flex-wrap gap-2">
                  {confirmResult.stored_memories[0] && (
                    <>
                      <Link
                        to={`/explorer?memory_id=${encodeURIComponent(confirmResult.stored_memories[0].memory_id)}`}
                        className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-slate-200 hover:border-cyan-500/40"
                      >
                        Inspect in Explorer
                      </Link>
                      <Link
                        to={`/graph?entity_id=${encodeURIComponent(confirmResult.stored_memories[0].entity_id || '')}`}
                        className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-3 py-1.5 text-cyan-300"
                      >
                        Inspect in Graph
                      </Link>
                      <Link
                        to={`/timeline?entity_id=${encodeURIComponent(confirmResult.stored_memories[0].entity_id || '')}`}
                        className="rounded-lg border border-blue-500/30 bg-blue-500/10 px-3 py-1.5 text-blue-300"
                      >
                        View Timeline
                      </Link>
                    </>
                  )}
                  <Link
                    to="/decisions"
                    className="rounded-lg border border-purple-500/30 bg-purple-500/10 px-3 py-1.5 text-purple-300"
                  >
                    Audit Decisions
                  </Link>
                </div>
              </div>
            )}

            {analyzing ? (
              <div className="flex flex-col items-center justify-center rounded-xl border border-slate-800 bg-slate-950/50 py-16 text-center">
                <Loader2 className="h-8 w-8 animate-spin text-cyan-400" aria-hidden="true" />
                <p className="mt-3 text-sm font-medium text-white">
                  Extracting structured facts & matching existing memories...
                </p>
                <p className="mt-1 text-xs text-slate-400">
                  Calling Gemini extraction engine, resolving Neo4j entities, and computing embeddings.
                </p>
              </div>
            ) : !analysisPreview ? (
              <div className="rounded-xl border border-dashed border-slate-800 bg-slate-950/40 p-10 text-center text-xs text-slate-400">
                Enter natural-language information on the left and click{' '}
                <strong className="text-cyan-300">Analyze Memory</strong> to inspect
                extracted facts, missing fields, entity candidates, and related memories
                before saving.
              </div>
            ) : (
              <div className="space-y-5">
                {/* Preview Metadata */}
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-800 bg-slate-950/60 px-3.5 py-2.5 text-xs">
                  <span className="font-mono text-cyan-300">
                    {analysisPreview.analysis_id}
                  </span>
                  <div className="flex flex-wrap items-center gap-3 text-slate-400">
                    <span>
                      Facts: <strong className="text-white">{editableFacts.length}</strong>
                    </span>
                    <span>
                      Relationships:{' '}
                      <strong className="text-white">{editableRels.length}</strong>
                    </span>
                    <span className="font-mono">
                      {analysisPreview.processing_time_ms} ms
                    </span>
                  </div>
                </div>

                {analysisPreview.warnings?.length > 0 && (
                  <div className="space-y-1 rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
                    {analysisPreview.warnings.map((w, i) => (
                      <p key={i} className="flex items-start gap-2">
                        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" aria-hidden="true" />
                        <span>{w}</span>
                      </p>
                    ))}
                  </div>
                )}

                {analysisPreview.missing_fields?.length > 0 && (
                  <div className="rounded-xl border border-amber-500/25 bg-slate-950/60 p-3 text-xs text-amber-300">
                    Missing information flagged by extraction:{' '}
                    <span className="font-mono">
                      {analysisPreview.missing_fields.join(', ')}
                    </span>
                  </div>
                )}

                {/* Extracted Facts Editor */}
                <div className="space-y-4">
                  {editableFacts.map((fact, idx) => (
                    <div
                      key={fact.fact_id || idx}
                      className={`space-y-4 rounded-xl border p-4 ${
                        fact.selected
                          ? 'border-cyan-500/35 bg-slate-950/75'
                          : 'border-slate-800/70 bg-slate-950/35 opacity-60'
                      }`}
                    >
                      <FactDecisionPanel
                        fact={fact}
                        idx={idx}
                        updateFactField={updateFactField}
                      />
                      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/80 pb-2.5">
                        <label className="flex items-center gap-2 text-xs font-semibold text-white">
                          <input
                            type="checkbox"
                            checked={fact.selected}
                            onChange={(e) =>
                              updateFactField(idx, 'selected', e.target.checked)
                            }
                          />
                          Fact #{idx + 1} ({fact.fact_id})
                        </label>

                        <div className="flex flex-wrap items-center gap-2 text-[11px]">
                          <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-purple-300">
                            assertion: {fact.assertion_type}
                          </span>
                          <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-slate-300">
                            precision: {fact.temporal_precision}
                          </span>
                        </div>
                      </div>

                      {/* Entity Resolution Bar */}
                      {fact.resolution && (
                        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3 text-xs">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="text-slate-300">
                              Entity Resolution:{' '}
                              <span className="font-mono text-cyan-300">
                                {fact.resolution.match_type}
                              </span>
                            </span>
                            {fact.resolution.requires_review && (
                              <span className="rounded bg-amber-500/15 px-2 py-0.5 text-[11px] text-amber-300">
                                Review Entity Candidate
                              </span>
                            )}
                          </div>
                          {fact.resolution.candidates?.length > 0 && (
                            <select
                              value={fact.entity_id || ''}
                              onChange={(e) =>
                                handleSelectEntityCandidate(idx, e.target.value)
                              }
                              className="mt-2 w-full rounded-lg border border-slate-800 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
                            >
                              <option value="">
                                Create New Entity: "{fact.entity}"
                              </option>
                              {fact.resolution.candidates.map((cand) => (
                                <option key={cand.entity_id} value={cand.entity_id}>
                                  Match Existing: {cand.canonical_name} ({cand.match_type}
                                  {cand.similarity !== null && cand.similarity !== undefined
                                    ? ` · sim ${cand.similarity}`
                                    : ''}
                                  )
                                </option>
                              ))}
                            </select>
                          )}
                        </div>
                      )}

                      {/* Editable Fields */}
                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 text-xs">
                        <div>
                          <label className="mb-1 block text-[11px] text-slate-400">
                            Entity
                          </label>
                          <input
                            value={fact.entity}
                            onChange={(e) =>
                              updateFactField(idx, 'entity', e.target.value)
                            }
                            className="w-full rounded-lg border border-slate-800 bg-slate-900 px-2.5 py-1.5 text-white"
                          />
                        </div>
                        <div>
                          <label className="mb-1 block text-[11px] text-slate-400">
                            Property
                          </label>
                          <input
                            value={fact.property}
                            onChange={(e) =>
                              updateFactField(idx, 'property', e.target.value)
                            }
                            className="w-full rounded-lg border border-slate-800 bg-slate-900 px-2.5 py-1.5 font-mono text-white"
                          />
                        </div>
                        <div>
                          <label className="mb-1 block text-[11px] text-slate-400">
                            Value
                          </label>
                          <input
                            value={fact.value}
                            onChange={(e) =>
                              updateFactField(idx, 'value', e.target.value)
                            }
                            className="w-full rounded-lg border border-slate-800 bg-slate-900 px-2.5 py-1.5 font-mono text-white"
                          />
                        </div>
                        <div>
                          <label className="mb-1 block text-[11px] text-slate-400">
                            Context JSON
                          </label>
                          <input
                            value={fact.contextJson}
                            onChange={(e) =>
                              updateFactField(idx, 'contextJson', e.target.value)
                            }
                            className="w-full rounded-lg border border-slate-800 bg-slate-900 px-2.5 py-1.5 font-mono text-purple-200"
                          />
                        </div>
                        <div>
                          <label className="mb-1 block text-[11px] text-slate-400">
                            Valid From
                          </label>
                          <input
                            value={fact.valid_from}
                            onChange={(e) =>
                              updateFactField(idx, 'valid_from', e.target.value)
                            }
                            placeholder="YYYY-MM-DD or YYYY-MM"
                            className="w-full rounded-lg border border-slate-800 bg-slate-900 px-2.5 py-1.5 font-mono text-white"
                          />
                        </div>
                        <div>
                          <label className="mb-1 block text-[11px] text-slate-400">
                            Save Status
                          </label>
                          <select
                            value={fact.status}
                            onChange={(e) =>
                              updateFactField(idx, 'status', e.target.value)
                            }
                            className="w-full rounded-lg border border-slate-800 bg-slate-900 px-2.5 py-1.5 text-white"
                          >
                            <option value="pending_review">pending_review (default)</option>
                            <option value="scheduled">scheduled</option>
                            <option value="disputed">disputed</option>
                          </select>
                        </div>
                      </div>

                      {(fact.missing_fields?.length > 0 ||
                        fact.ambiguities?.length > 0) && (
                        <div className="space-y-1 text-[11px] text-amber-300">
                          {fact.missing_fields?.length > 0 && (
                            <p>Missing: {fact.missing_fields.join(', ')}</p>
                          )}
                          {fact.ambiguities?.map((amb, aIdx) => (
                            <p key={aIdx}>Note: {amb}</p>
                          ))}
                        </div>
                      )}

                      {/* Related Existing Memories */}
                      <div className="space-y-2 border-t border-slate-800/80 pt-3">
                        <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                          Related Existing Memories ({fact.related_memories?.length || 0})
                        </p>
                        <RelatedMemoryComparison
                          incomingFact={{
                            ...fact,
                            context: (() => {
                              try {
                                return JSON.parse(fact.contextJson || '{}');
                              } catch {
                                return {};
                              }
                            })(),
                          }}
                          candidates={fact.related_memories}
                        />
                      </div>
                    </div>
                  ))}
                </div>

                {/* Extracted Relationships */}
                {editableRels.length > 0 && (
                  <div className="space-y-2 rounded-xl border border-blue-500/25 bg-slate-950/60 p-4">
                    <div className="flex items-center gap-2 text-xs font-semibold text-blue-300">
                      <GitBranch className="h-4 w-4" aria-hidden="true" />
                      Extracted Entity Relationships
                    </div>
                    {editableRels.map((rel, rIdx) => (
                      <label
                        key={rel.rel_key}
                        className="flex items-center gap-2.5 text-xs text-slate-200"
                      >
                        <input
                          type="checkbox"
                          checked={rel.selected}
                          onChange={(e) =>
                            setEditableRels((p) =>
                              p.map((item, i) =>
                                i === rIdx
                                  ? { ...item, selected: e.target.checked }
                                  : item
                              )
                            )
                          }
                        />
                        <span className="font-semibold text-white">
                          {rel.source_entity}
                        </span>
                        <span className="rounded bg-blue-500/15 px-2 py-0.5 font-mono text-[11px] text-blue-300">
                          {rel.relationship_type}
                        </span>
                        <span className="font-semibold text-white">
                          {rel.target_entity}
                        </span>
                      </label>
                    ))}
                  </div>
                )}

                <div className="flex flex-wrap items-center justify-end gap-3 border-t border-slate-800/80 pt-4">
                  <button
                    type="button"
                    onClick={() => {
                      setAnalysisPreview(null);
                      setEditableFacts([]);
                      setEditableRels([]);
                    }}
                    className="rounded-xl border border-slate-700 px-4 py-2 text-xs font-medium text-slate-300 hover:text-white"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    disabled={confirming}
                    onClick={handleConfirmAndSave}
                    className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-emerald-500 to-cyan-600 px-5 py-2.5 text-xs font-semibold text-white shadow-lg shadow-emerald-500/15 hover:from-emerald-400 hover:to-cyan-500 disabled:opacity-50"
                  >
                    <Save className="h-4 w-4" aria-hidden="true" />
                    {confirming ? 'Persisting Memories...' : 'Confirm & Save Selected'}
                  </button>
                </div>
              </div>
            )}
          </section>
        </div>
        </div>
      ) : (
        /* MANUAL STRUCTURED ENTRY MODE (Phase 2 Preserved) */
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
          <form
            onSubmit={handleManualSubmit}
            className="space-y-5 rounded-2xl border border-slate-800/80 bg-[#0b1120]/95 p-6 xl:col-span-2"
          >
            {submitError && (
              <div className="flex items-start gap-2.5 rounded-xl border border-red-500/30 bg-red-500/10 p-3.5 text-xs text-red-200">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" aria-hidden="true" />
                <span>{submitError}</span>
              </div>
            )}

            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">
                Raw Memory Statement <span className="text-rose-400">*</span>
              </label>
              <textarea
                required
                rows={3}
                value={form.raw_text}
                onChange={(e) => updateField('raw_text', e.target.value)}
                placeholder="e.g., Server A uses Python 3.12 in production."
                className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
              />
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Entity Name <span className="text-rose-400">*</span>
                </label>
                <input
                  required
                  list="entity-suggestions"
                  value={form.entity}
                  onChange={(e) => updateField('entity', e.target.value)}
                  placeholder="e.g., Server A"
                  className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
                />
                <datalist id="entity-suggestions">
                  {entities.map((ent) => (
                    <option key={ent.entity_id} value={ent.canonical_name} />
                  ))}
                </datalist>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Entity Type
                </label>
                <input
                  value={form.entity_type}
                  onChange={(e) => updateField('entity_type', e.target.value)}
                  className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3.5 py-2.5 text-sm text-white"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Property <span className="text-rose-400">*</span>
                </label>
                <input
                  required
                  value={form.property}
                  onChange={(e) => updateField('property', e.target.value)}
                  placeholder="e.g., python_version"
                  className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3.5 py-2.5 text-sm text-white"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Value <span className="text-rose-400">*</span>
                </label>
                <input
                  required
                  value={form.value}
                  onChange={(e) => updateField('value', e.target.value)}
                  placeholder="e.g., 3.12"
                  className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3.5 py-2.5 text-sm text-white"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Data Type
                </label>
                <select
                  value={form.data_type}
                  onChange={(e) => updateField('data_type', e.target.value)}
                  className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3.5 py-2.5 text-sm text-white"
                >
                  {DATA_TYPES.map((dt) => (
                    <option key={dt} value={dt}>
                      {dt}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Memory Status
                </label>
                <select
                  value={form.status}
                  onChange={(e) => updateField('status', e.target.value)}
                  className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3.5 py-2.5 text-sm text-white"
                >
                  {MEMORY_STATUSES.map((st) => (
                    <option key={st} value={st}>
                      {st}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <label className="text-xs font-medium text-slate-300">
                  Provenance Source <span className="text-rose-400">*</span>
                </label>
                <button
                  type="button"
                  onClick={() => setShowSourceForm((prev) => !prev)}
                  className="inline-flex items-center gap-1 text-xs font-medium text-cyan-400 hover:text-cyan-300"
                >
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  Register New Source
                </button>
              </div>
              <select
                required
                value={form.source_id}
                onChange={(e) => updateField('source_id', e.target.value)}
                disabled={loadingRefs || sources.length === 0}
                className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3.5 py-2.5 text-sm text-white"
              >
                {sources.length === 0 ? (
                  <option value="">No registered sources — create one above</option>
                ) : (
                  sources.map((src) => (
                    <option key={src.source_id} value={src.source_id}>
                      {src.source_name} ({src.source_type} ·{' '}
                      {src.verified ? 'Verified' : 'Unverified'})
                    </option>
                  ))
                )}
              </select>
            </div>

            <div className="space-y-2.5">
              <div className="flex items-center justify-between">
                <label className="text-xs font-medium text-slate-300">
                  Context Attributes
                </label>
                <button
                  type="button"
                  onClick={() =>
                    setContextRows((p) => [...p, { key: '', value: '' }])
                  }
                  className="inline-flex items-center gap-1 text-xs font-medium text-cyan-400 hover:text-cyan-300"
                >
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  Add Key
                </button>
              </div>
              <div className="space-y-2">
                {contextRows.map((row, index) => (
                  <div key={index} className="flex items-center gap-2">
                    <input
                      value={row.key}
                      onChange={(e) =>
                        setContextRows((p) =>
                          p.map((r, i) =>
                            i === index ? { ...r, key: e.target.value } : r
                          )
                        )
                      }
                      placeholder="key"
                      className="w-1/2 rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-2 text-xs text-white"
                    />
                    <input
                      value={row.value}
                      onChange={(e) =>
                        setContextRows((p) =>
                          p.map((r, i) =>
                            i === index ? { ...r, value: e.target.value } : r
                          )
                        )
                      }
                      placeholder="value"
                      className="w-1/2 rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-2 text-xs text-white"
                    />
                    <button
                      type="button"
                      onClick={() =>
                        setContextRows((p) => p.filter((_, i) => i !== index))
                      }
                      className="rounded-lg border border-slate-800 p-2 text-slate-400 hover:text-rose-400"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Valid From
                </label>
                <input
                  type="date"
                  value={form.valid_from}
                  onChange={(e) => updateField('valid_from', e.target.value)}
                  className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-2 text-sm text-white"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Valid Until
                </label>
                <input
                  type="date"
                  value={form.valid_until}
                  onChange={(e) => updateField('valid_until', e.target.value)}
                  className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-2 text-sm text-white"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Optional Tags
                </label>
                <input
                  value={form.tags}
                  onChange={(e) => updateField('tags', e.target.value)}
                  placeholder="python, server"
                  className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-2 text-sm text-white"
                />
              </div>
            </div>

            <div className="flex justify-end border-t border-slate-800/80 pt-4">
              <button
                type="submit"
                disabled={submitting || !form.source_id}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-5 py-2.5 text-sm font-medium text-white"
              >
                <Save className="h-4 w-4" aria-hidden="true" />
                {submitting ? 'Saving Memory...' : 'Save Memory'}
              </button>
            </div>
          </form>

          <section className="rounded-2xl border border-slate-800/80 bg-[#0b1120]/95 p-5">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Database className="h-4 w-4 text-cyan-400" aria-hidden="true" />
              Persistence Result
            </div>

            {!savedMemory ? (
              <p className="mt-3 text-xs leading-relaxed text-slate-400">
                Submit the manual structured memory form to store a record directly in
                Neo4j.
              </p>
            ) : (
              <div className="mt-4 space-y-3 text-xs">
                <div className="flex items-center gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-emerald-300">
                  <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>Stored in Neo4j primary graph database.</span>
                </div>
                <dl className="space-y-2 rounded-xl border border-slate-800 bg-slate-950/60 p-3.5">
                  <div className="flex justify-between gap-2">
                    <dt className="text-slate-400">Memory ID</dt>
                    <dd className="font-mono text-cyan-300">{savedMemory.memory_id}</dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-slate-400">Entity</dt>
                    <dd className="text-white">{savedMemory.entity}</dd>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <dt className="text-slate-400">Status</dt>
                    <dd>
                      <MemoryStatusBadge status={savedMemory.status} size="sm" />
                    </dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-slate-400">Context</dt>
                    <dd className="text-purple-300">
                      {formatContextSummary(savedMemory.context)}
                    </dd>
                  </div>
                </dl>
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
