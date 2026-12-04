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
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#625BF6]/30 bg-[#EEF0FF] px-3 py-1 font-mono text-[11px] font-semibold text-[#625BF6]">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            AI Extraction &amp; Reasoning
          </span>
        }
        actions={
          <div className="inline-flex rounded-2xl border border-[#D8DAD0] bg-[#FFFFFF] p-1 shadow-[0_1px_0_rgba(32,36,32,0.06)]">
            <button
              type="button"
              onClick={() => setMode('ai')}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-1.5 text-xs font-semibold transition ${
                mode === 'ai'
                  ? 'border border-[#202420]/20 bg-[#D5F24B] text-[#202420] shadow-sm'
                  : 'text-[#525852] hover:bg-[#EFEFE8] hover:text-[#202420]'
              }`}
            >
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              AI Natural Language
            </button>
            <button
              type="button"
              onClick={() => setMode('manual')}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-1.5 text-xs font-semibold transition ${
                mode === 'manual'
                  ? 'bg-[#202420] text-[#F7F7F2] shadow-sm'
                  : 'text-[#525852] hover:bg-[#EFEFE8] hover:text-[#202420]'
              }`}
            >
              <PlusCircle className="h-3.5 w-3.5" aria-hidden="true" />
              Manual Structured
            </button>
          </div>
        }
      />

      {refsError && (
        <div className="flex items-start gap-2.5 rounded-2xl border border-[#E76F51]/40 bg-[#FDF0EC] p-4 text-xs text-[#9A3412]">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E76F51]" aria-hidden="true" />
          <div>
            <p className="font-semibold text-[#202420]">Database reference lookup warning</p>
            <p className="mt-0.5 text-[#7C2D12]">{refsError}</p>
          </div>
        </div>
      )}

      {showSourceForm && (
        <form
          onSubmit={handleCreateSource}
          className="space-y-3 rounded-2xl border border-[#202420]/20 bg-[#FFFFFF] p-5 shadow-[0_3px_0_rgba(32,36,32,0.08)]"
        >
          <div className="flex items-center justify-between">
            <h2 className="font-display text-sm font-bold text-[#202420]">
              Register Provenance Source
            </h2>
            <button
              type="button"
              onClick={() => setShowSourceForm(false)}
              className="rounded-lg px-2 py-1 text-xs font-medium text-[#525852] hover:bg-[#EFEFE8] hover:text-[#202420]"
            >
              Close
            </button>
          </div>
          {sourceError && (
            <p className="rounded-xl border border-[#E76F51]/40 bg-[#FDF0EC] p-2.5 text-xs text-[#9A3412]">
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
              className="rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3 py-2 text-xs text-[#202420] placeholder-[#7C827C] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
            />
            <select
              value={sourceForm.source_type}
              onChange={(e) =>
                setSourceForm((p) => ({ ...p, source_type: e.target.value }))
              }
              className="rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3 py-2 text-xs text-[#202420] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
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
              className="rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3 py-2 font-mono text-xs text-[#202420] placeholder-[#7C827C] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
            />
            <div className="flex items-center justify-between gap-3">
              <label className="flex items-center gap-2 text-xs font-medium text-[#202420]">
                <input
                  type="checkbox"
                  checked={sourceForm.verified}
                  onChange={(e) =>
                    setSourceForm((p) => ({ ...p, verified: e.target.checked }))
                  }
                  className="accent-[#625BF6]"
                />
                Verified
              </label>
              <button
                type="submit"
                disabled={sourceSubmitting}
                className="rounded-xl border border-[#202420] bg-[#D5F24B] px-4 py-2 text-xs font-semibold text-[#202420] shadow-[0_2px_0_#202420] transition hover:bg-[#cae83c] disabled:opacity-50"
              >
                {sourceSubmitting ? 'Saving...' : 'Create Source'}
              </button>
            </div>
          </div>
        </form>
      )}

      {mode === 'ai' ? (
        <div className="space-y-4">
          {/* Neural Atlas Three-Stage Ingestion Workflow Stepper */}
          <div className="grid grid-cols-1 gap-2 rounded-2xl border border-[#D8DAD0] bg-[#FFFFFF] p-3 text-xs shadow-[0_2px_0_rgba(32,36,32,0.05)] sm:grid-cols-3">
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
                className={`flex items-center gap-2.5 rounded-xl border px-3 py-2 transition ${
                  st.active
                    ? 'border-[#202420] bg-[#F4FBE0] text-[#202420]'
                    : st.done
                    ? 'border-[#625BF6]/35 bg-[#EEF0FF] text-[#202420]'
                    : 'border-[#E5E6DD] bg-[#F7F7F2] text-[#6B726B]'
                }`}
              >
                <span
                  className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full font-mono text-[11px] font-bold ${
                    st.active
                      ? 'border border-[#202420] bg-[#D5F24B] text-[#202420]'
                      : st.done
                      ? 'bg-[#625BF6] text-white'
                      : 'border border-[#D8DAD0] bg-[#FFFFFF] text-[#6B726B]'
                  }`}
                >
                  {st.num}
                </span>
                <span className="truncate font-semibold">{st.label}</span>
              </div>
            ))}
          </div>

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
          {/* LEFT: Natural-Language Input */}
          <form
            onSubmit={handleAnalyze}
            className="space-y-4 rounded-2xl border border-[#D8DAD0] bg-[#FFFFFF] p-6 shadow-[0_2px_0_rgba(32,36,32,0.06)] xl:col-span-5"
          >
            <div className="flex items-center justify-between">
              <h2 className="font-display text-base font-bold text-[#202420]">
                Natural-Language Statement
              </h2>
              <button
                type="button"
                onClick={() => setShowSourceForm((v) => !v)}
                className="inline-flex items-center gap-1 rounded-lg border border-[#625BF6]/25 bg-[#EEF0FF] px-2.5 py-1 text-xs font-semibold text-[#625BF6] hover:bg-[#e3e6ff]"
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
                className="w-full rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3.5 py-2.5 text-sm text-[#202420] placeholder-[#7C827C] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
              />
              <div className="mt-2.5 flex flex-wrap gap-1.5">
                {AI_EXAMPLES.map((sample, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => setAiInput(sample)}
                    className="rounded-lg border border-[#D8DAD0] bg-[#F7F7F2] px-2.5 py-1 font-mono text-[11px] font-medium text-[#525852] transition hover:border-[#625BF6] hover:bg-[#EEF0FF] hover:text-[#625BF6]"
                  >
                    Example {idx + 1}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-semibold text-[#202420]">
                Source Selection <span className="text-[#E76F51]">*</span>
              </label>
              <select
                required
                value={aiSourceId}
                onChange={(e) => setAiSourceId(e.target.value)}
                disabled={loadingRefs || sources.length === 0}
                className="w-full rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3 py-2 text-xs text-[#202420] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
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
              <label className="mb-1.5 block text-xs font-semibold text-[#202420]">
                Optional Effective / Reference Date
              </label>
              <input
                type="date"
                value={aiEffectiveDate}
                onChange={(e) => setAiEffectiveDate(e.target.value)}
                className="w-full rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3 py-2 font-mono text-xs text-[#202420] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
              />
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold text-[#202420]">
                  Optional Context (leave empty if unspecified)
                </label>
                <button
                  type="button"
                  onClick={() =>
                    setAiContextRows((p) => [...p, { key: '', value: '' }])
                  }
                  className="inline-flex items-center gap-1 text-xs font-semibold text-[#625BF6] hover:text-[#4d46db]"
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
                    className="w-1/2 rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3 py-1.5 font-mono text-xs text-[#202420] placeholder-[#7C827C] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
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
                    className="w-1/2 rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3 py-1.5 font-mono text-xs text-[#202420] placeholder-[#7C827C] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={() =>
                      setAiContextRows((p) => p.filter((_, i) => i !== index))
                    }
                    className="rounded-lg border border-[#D8DAD0] bg-[#F7F7F2] p-1.5 text-[#525852] hover:border-[#E76F51]/40 hover:bg-[#FDF0EC] hover:text-[#E76F51]"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </div>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-3 border-t border-[#E5E6DD] pt-4">
              <button
                type="submit"
                disabled={analyzing || !aiSourceId || !aiInput.trim()}
                className="inline-flex flex-1 items-center justify-center gap-2 rounded-xl border border-[#202420] bg-[#625BF6] px-4 py-2.5 text-sm font-semibold text-white shadow-[0_2px_0_#202420] transition hover:bg-[#524be0] disabled:cursor-not-allowed disabled:opacity-50"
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
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3.5 py-2.5 text-xs font-semibold text-[#525852] hover:border-[#202420]/30 hover:text-[#202420]"
              >
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                Reset
              </button>
            </div>

            <div className="flex items-start gap-2 rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] p-3 text-[11px] text-[#525852]">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#625BF6]" aria-hidden="true" />
              <span>
                Analysis is strictly read-only. Extracted memories save as{' '}
                <code className="rounded bg-[#EEF0FF] px-1.5 py-0.5 font-mono text-[#625BF6]">
                  pending_review
                </code>{' '}
                only after you confirm.
              </span>
            </div>
          </form>

          {/* RIGHT: AI Extraction Preview, Entity Resolution & Related Memories */}
          <section className="space-y-4 rounded-2xl border border-[#D8DAD0] bg-[#FFFFFF] p-6 shadow-[0_2px_0_rgba(32,36,32,0.06)] xl:col-span-7">
            <h2 className="font-display text-base font-bold text-[#202420]">
              AI Extraction Preview &amp; Semantic Matching
            </h2>

            {analyzeError && (
              <div className="space-y-2 rounded-xl border border-[#E76F51]/40 bg-[#FDF0EC] p-4 text-xs text-[#9A3412]">
                <div className="flex items-start gap-2">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E76F51]" aria-hidden="true" />
                  <span>{analyzeError}</span>
                </div>
                <button
                  type="button"
                  onClick={() => setMode('manual')}
                  className="rounded-lg border border-[#202420]/20 bg-[#FFFFFF] px-3 py-1.5 text-xs font-semibold text-[#202420] hover:border-[#202420]"
                >
                  Switch to Manual Structured Entry →
                </button>
              </div>
            )}

            {confirmError && (
              <div className="flex items-start gap-2 rounded-xl border border-[#E76F51]/40 bg-[#FDF0EC] p-3.5 text-xs text-[#9A3412]">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E76F51]" aria-hidden="true" />
                <span>{confirmError}</span>
              </div>
            )}

            {confirmResult && (
              <div className="space-y-3 rounded-2xl border border-[#202420]/20 bg-[#F4FBE0] p-4 text-xs">
                <div className="flex items-center gap-2 font-semibold text-[#202420]">
                  <span className="flex h-6 w-6 items-center justify-center rounded-lg border border-[#202420] bg-[#D5F24B]">
                    <CheckCircle2 className="h-3.5 w-3.5 text-[#202420]" aria-hidden="true" />
                  </span>
                  <span>
                    Saved {confirmResult.stored_memories.length} memory record(s) and{' '}
                    {confirmResult.stored_relationships.length} relationship(s).
                  </span>
                </div>
                <div className="space-y-1.5">
                  {confirmResult.stored_memories.map((m) => (
                    <div
                      key={m.memory_id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#D8DAD0] bg-[#FFFFFF] px-3 py-2"
                    >
                      <span className="font-mono text-[#202420]">
                        {m.memory_id} · {m.entity} ({m.property} = {m.value})
                      </span>
                      <div className="flex items-center gap-2">
                        <MemoryStatusBadge status={m.status} size="sm" />
                        <span className="font-mono text-[11px] text-[#525852]">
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
                        className="rounded-lg border border-[#D8DAD0] bg-[#FFFFFF] px-3 py-1.5 font-semibold text-[#202420] hover:border-[#202420]"
                      >
                        Inspect in Explorer
                      </Link>
                      <Link
                        to={`/graph?entity_id=${encodeURIComponent(confirmResult.stored_memories[0].entity_id || '')}`}
                        className="rounded-lg border border-[#202420]/20 bg-[#D5F24B] px-3 py-1.5 font-semibold text-[#202420] hover:bg-[#cbe83d]"
                      >
                        Inspect in Graph
                      </Link>
                      <Link
                        to={`/timeline?entity_id=${encodeURIComponent(confirmResult.stored_memories[0].entity_id || '')}`}
                        className="rounded-lg border border-[#625BF6]/30 bg-[#EEF0FF] px-3 py-1.5 font-semibold text-[#625BF6]"
                      >
                        View Timeline
                      </Link>
                    </>
                  )}
                  <Link
                    to="/decisions"
                    className="rounded-lg border border-[#D8DAD0] bg-[#F7F7F2] px-3 py-1.5 font-semibold text-[#202420] hover:border-[#625BF6]"
                  >
                    Audit Decisions
                  </Link>
                </div>
              </div>
            )}

            {analyzing ? (
              <div className="flex flex-col items-center justify-center rounded-2xl border border-[#D8DAD0] bg-[#F7F7F2] py-16 text-center">
                <Loader2 className="h-8 w-8 animate-spin text-[#625BF6]" aria-hidden="true" />
                <p className="mt-3 font-display text-sm font-bold text-[#202420]">
                  Extracting structured facts &amp; matching existing memories...
                </p>
                <p className="mt-1 text-xs text-[#525852]">
                  Calling Gemini extraction engine, resolving Neo4j entities, and computing embeddings.
                </p>
              </div>
            ) : !analysisPreview ? (
              <div className="rounded-2xl border border-dashed border-[#D8DAD0] bg-[#F7F7F2] p-10 text-center text-xs text-[#525852]">
                Enter natural-language information on the left and click{' '}
                <strong className="font-semibold text-[#625BF6]">Analyze Memory</strong> to inspect
                extracted facts, missing fields, entity candidates, and related memories
                before saving.
              </div>
            ) : (
              <div className="space-y-5">
                {/* Preview Metadata */}
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3.5 py-2.5 text-xs">
                  <span className="font-mono font-semibold text-[#625BF6]">
                    {analysisPreview.analysis_id}
                  </span>
                  <div className="flex flex-wrap items-center gap-3 text-[#525852]">
                    <span>
                      Facts: <strong className="font-semibold text-[#202420]">{editableFacts.length}</strong>
                    </span>
                    <span>
                      Relationships:{' '}
                      <strong className="font-semibold text-[#202420]">{editableRels.length}</strong>
                    </span>
                    <span className="font-mono text-[#202420]">
                      {analysisPreview.processing_time_ms} ms
                    </span>
                  </div>
                </div>

                {analysisPreview.warnings?.length > 0 && (
                  <div className="space-y-1 rounded-xl border border-[#E76F51]/40 bg-[#FDF0EC] p-3 text-xs text-[#9A3412]">
                    {analysisPreview.warnings.map((w, i) => (
                      <p key={i} className="flex items-start gap-2">
                        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#E76F51]" aria-hidden="true" />
                        <span>{w}</span>
                      </p>
                    ))}
                  </div>
                )}

                {analysisPreview.missing_fields?.length > 0 && (
                  <div className="rounded-xl border border-[#E76F51]/35 bg-[#FDF0EC] p-3 text-xs text-[#9A3412]">
                    Missing information flagged by extraction:{' '}
                    <span className="font-mono font-semibold text-[#202420]">
                      {analysisPreview.missing_fields.join(', ')}
                    </span>
                  </div>
                )}

                {/* Extracted Facts Editor */}
                <div className="space-y-4">
                  {editableFacts.map((fact, idx) => (
                    <div
                      key={fact.fact_id || idx}
                      className={`space-y-4 rounded-2xl border p-4 transition ${
                        fact.selected
                          ? 'border-[#202420]/25 bg-[#F7F7F2]'
                          : 'border-[#E5E6DD] bg-[#F7F7F2]/50 opacity-60'
                      }`}
                    >
                      <FactDecisionPanel
                        fact={fact}
                        idx={idx}
                        updateFactField={updateFactField}
                      />
                      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#D8DAD0] pb-2.5">
                        <label className="flex items-center gap-2 text-xs font-semibold text-[#202420]">
                          <input
                            type="checkbox"
                            checked={fact.selected}
                            onChange={(e) =>
                              updateFactField(idx, 'selected', e.target.checked)
                            }
                            className="accent-[#625BF6]"
                          />
                          Fact #{idx + 1} ({fact.fact_id})
                        </label>

                        <div className="flex flex-wrap items-center gap-2 text-[11px]">
                          <span className="rounded-md border border-[#625BF6]/25 bg-[#EEF0FF] px-2 py-0.5 font-mono font-semibold text-[#625BF6]">
                            assertion: {fact.assertion_type}
                          </span>
                          <span className="rounded-md border border-[#D8DAD0] bg-[#FFFFFF] px-2 py-0.5 font-mono text-[#525852]">
                            precision: {fact.temporal_precision}
                          </span>
                        </div>
                      </div>

                      {/* Entity Resolution Bar */}
                      {fact.resolution && (
                        <div className="rounded-xl border border-[#D8DAD0] bg-[#FFFFFF] p-3 text-xs">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="text-[#525852]">
                              Entity Resolution:{' '}
                              <span className="font-mono font-semibold text-[#625BF6]">
                                {fact.resolution.match_type}
                              </span>
                            </span>
                            {fact.resolution.requires_review && (
                              <span className="rounded-md border border-[#E76F51]/35 bg-[#FDF0EC] px-2 py-0.5 text-[11px] font-semibold text-[#9A3412]">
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
                              className="mt-2 w-full rounded-lg border border-[#D8DAD0] bg-[#F7F7F2] px-2.5 py-1.5 text-xs text-[#202420] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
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
                      <div className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-3">
                        <div>
                          <label className="mb-1 block text-[11px] font-semibold text-[#525852]">
                            Entity
                          </label>
                          <input
                            value={fact.entity}
                            onChange={(e) =>
                              updateFactField(idx, 'entity', e.target.value)
                            }
                            className="w-full rounded-lg border border-[#D8DAD0] bg-[#FFFFFF] px-2.5 py-1.5 text-[#202420] focus:border-[#625BF6] focus:outline-none"
                          />
                        </div>
                        <div>
                          <label className="mb-1 block text-[11px] font-semibold text-[#525852]">
                            Property
                          </label>
                          <input
                            value={fact.property}
                            onChange={(e) =>
                              updateFactField(idx, 'property', e.target.value)
                            }
                            className="w-full rounded-lg border border-[#D8DAD0] bg-[#FFFFFF] px-2.5 py-1.5 font-mono text-[#202420] focus:border-[#625BF6] focus:outline-none"
                          />
                        </div>
                        <div>
                          <label className="mb-1 block text-[11px] font-semibold text-[#525852]">
                            Value
                          </label>
                          <input
                            value={fact.value}
                            onChange={(e) =>
                              updateFactField(idx, 'value', e.target.value)
                            }
                            className="w-full rounded-lg border border-[#D8DAD0] bg-[#FFFFFF] px-2.5 py-1.5 font-mono text-[#202420] focus:border-[#625BF6] focus:outline-none"
                          />
                        </div>
                        <div>
                          <label className="mb-1 block text-[11px] font-semibold text-[#525852]">
                            Context JSON
                          </label>
                          <input
                            value={fact.contextJson}
                            onChange={(e) =>
                              updateFactField(idx, 'contextJson', e.target.value)
                            }
                            className="w-full rounded-lg border border-[#D8DAD0] bg-[#FFFFFF] px-2.5 py-1.5 font-mono text-[#625BF6] focus:border-[#625BF6] focus:outline-none"
                          />
                        </div>
                        <div>
                          <label className="mb-1 block text-[11px] font-semibold text-[#525852]">
                            Valid From
                          </label>
                          <input
                            value={fact.valid_from}
                            onChange={(e) =>
                              updateFactField(idx, 'valid_from', e.target.value)
                            }
                            placeholder="YYYY-MM-DD or YYYY-MM"
                            className="w-full rounded-lg border border-[#D8DAD0] bg-[#FFFFFF] px-2.5 py-1.5 font-mono text-[#202420] focus:border-[#625BF6] focus:outline-none"
                          />
                        </div>
                        <div>
                          <label className="mb-1 block text-[11px] font-semibold text-[#525852]">
                            Save Status
                          </label>
                          <select
                            value={fact.status}
                            onChange={(e) =>
                              updateFactField(idx, 'status', e.target.value)
                            }
                            className="w-full rounded-lg border border-[#D8DAD0] bg-[#FFFFFF] px-2.5 py-1.5 text-[#202420] focus:border-[#625BF6] focus:outline-none"
                          >
                            <option value="pending_review">pending_review (default)</option>
                            <option value="scheduled">scheduled</option>
                            <option value="disputed">disputed</option>
                          </select>
                        </div>
                      </div>

                      {(fact.missing_fields?.length > 0 ||
                        fact.ambiguities?.length > 0) && (
                        <div className="space-y-1 rounded-xl border border-[#E76F51]/35 bg-[#FDF0EC] p-2.5 text-[11px] text-[#9A3412]">
                          {fact.missing_fields?.length > 0 && (
                            <p>Missing: {fact.missing_fields.join(', ')}</p>
                          )}
                          {fact.ambiguities?.map((amb, aIdx) => (
                            <p key={aIdx}>Note: {amb}</p>
                          ))}
                        </div>
                      )}

                      {/* Related Existing Memories */}
                      <div className="space-y-2 border-t border-[#D8DAD0] pt-3">
                        <p className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#525852]">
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
                  <div className="space-y-2 rounded-2xl border border-[#625BF6]/30 bg-[#EEF0FF]/60 p-4">
                    <div className="flex items-center gap-2 text-xs font-semibold text-[#625BF6]">
                      <GitBranch className="h-4 w-4" aria-hidden="true" />
                      Extracted Entity Relationships
                    </div>
                    {editableRels.map((rel, rIdx) => (
                      <label
                        key={rel.rel_key}
                        className="flex items-center gap-2.5 text-xs text-[#202420]"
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
                          className="accent-[#625BF6]"
                        />
                        <span className="font-semibold text-[#202420]">
                          {rel.source_entity}
                        </span>
                        <span className="rounded-md border border-[#625BF6]/25 bg-[#FFFFFF] px-2 py-0.5 font-mono text-[11px] font-semibold text-[#625BF6]">
                          {rel.relationship_type}
                        </span>
                        <span className="font-semibold text-[#202420]">
                          {rel.target_entity}
                        </span>
                      </label>
                    ))}
                  </div>
                )}

                <div className="flex flex-wrap items-center justify-end gap-3 border-t border-[#E5E6DD] pt-4">
                  <button
                    type="button"
                    onClick={() => {
                      setAnalysisPreview(null);
                      setEditableFacts([]);
                      setEditableRels([]);
                    }}
                    className="rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-4 py-2 text-xs font-semibold text-[#525852] hover:border-[#202420]/30 hover:text-[#202420]"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    disabled={confirming}
                    onClick={handleConfirmAndSave}
                    className="inline-flex items-center gap-2 rounded-xl border border-[#202420] bg-[#D5F24B] px-5 py-2.5 text-xs font-semibold text-[#202420] shadow-[0_2px_0_#202420] transition hover:bg-[#cae83c] disabled:opacity-50"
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
            className="space-y-5 rounded-2xl border border-[#D8DAD0] bg-[#FFFFFF] p-6 shadow-[0_2px_0_rgba(32,36,32,0.06)] xl:col-span-2"
          >
            {submitError && (
              <div className="flex items-start gap-2.5 rounded-xl border border-[#E76F51]/40 bg-[#FDF0EC] p-3.5 text-xs text-[#9A3412]">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E76F51]" aria-hidden="true" />
                <span>{submitError}</span>
              </div>
            )}

            <div>
              <label className="mb-1.5 block text-xs font-semibold text-[#202420]">
                Raw Memory Statement <span className="text-[#E76F51]">*</span>
              </label>
              <textarea
                required
                rows={3}
                value={form.raw_text}
                onChange={(e) => updateField('raw_text', e.target.value)}
                placeholder="e.g., Server A uses Python 3.12 in production."
                className="w-full rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3.5 py-2.5 text-sm text-[#202420] placeholder-[#7C827C] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
              />
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1.5 block text-xs font-semibold text-[#202420]">
                  Entity Name <span className="text-[#E76F51]">*</span>
                </label>
                <input
                  required
                  list="entity-suggestions"
                  value={form.entity}
                  onChange={(e) => updateField('entity', e.target.value)}
                  placeholder="e.g., Server A"
                  className="w-full rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3.5 py-2.5 text-sm text-[#202420] placeholder-[#7C827C] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
                />
                <datalist id="entity-suggestions">
                  {entities.map((ent) => (
                    <option key={ent.entity_id} value={ent.canonical_name} />
                  ))}
                </datalist>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-semibold text-[#202420]">
                  Entity Type
                </label>
                <input
                  value={form.entity_type}
                  onChange={(e) => updateField('entity_type', e.target.value)}
                  className="w-full rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3.5 py-2.5 text-sm text-[#202420] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-semibold text-[#202420]">
                  Property <span className="text-[#E76F51]">*</span>
                </label>
                <input
                  required
                  value={form.property}
                  onChange={(e) => updateField('property', e.target.value)}
                  placeholder="e.g., python_version"
                  className="w-full rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3.5 py-2.5 font-mono text-sm text-[#202420] placeholder-[#7C827C] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-semibold text-[#202420]">
                  Value <span className="text-[#E76F51]">*</span>
                </label>
                <input
                  required
                  value={form.value}
                  onChange={(e) => updateField('value', e.target.value)}
                  placeholder="e.g., 3.12"
                  className="w-full rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3.5 py-2.5 font-mono text-sm text-[#202420] placeholder-[#7C827C] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-semibold text-[#202420]">
                  Data Type
                </label>
                <select
                  value={form.data_type}
                  onChange={(e) => updateField('data_type', e.target.value)}
                  className="w-full rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3.5 py-2.5 text-sm text-[#202420] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
                >
                  {DATA_TYPES.map((dt) => (
                    <option key={dt} value={dt}>
                      {dt}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-semibold text-[#202420]">
                  Memory Status
                </label>
                <select
                  value={form.status}
                  onChange={(e) => updateField('status', e.target.value)}
                  className="w-full rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3.5 py-2.5 text-sm text-[#202420] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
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
                <label className="text-xs font-semibold text-[#202420]">
                  Provenance Source <span className="text-[#E76F51]">*</span>
                </label>
                <button
                  type="button"
                  onClick={() => setShowSourceForm((prev) => !prev)}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-[#625BF6] hover:text-[#4d46db]"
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
                className="w-full rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3.5 py-2.5 text-sm text-[#202420] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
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
                <label className="text-xs font-semibold text-[#202420]">
                  Context Attributes
                </label>
                <button
                  type="button"
                  onClick={() =>
                    setContextRows((p) => [...p, { key: '', value: '' }])
                  }
                  className="inline-flex items-center gap-1 text-xs font-semibold text-[#625BF6] hover:text-[#4d46db]"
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
                      className="w-1/2 rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3 py-2 font-mono text-xs text-[#202420] placeholder-[#7C827C] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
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
                      className="w-1/2 rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3 py-2 font-mono text-xs text-[#202420] placeholder-[#7C827C] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={() =>
                        setContextRows((p) => p.filter((_, i) => i !== index))
                      }
                      className="rounded-lg border border-[#D8DAD0] bg-[#F7F7F2] p-2 text-[#525852] hover:border-[#E76F51]/40 hover:bg-[#FDF0EC] hover:text-[#E76F51]"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <label className="mb-1.5 block text-xs font-semibold text-[#202420]">
                  Valid From
                </label>
                <input
                  type="date"
                  value={form.valid_from}
                  onChange={(e) => updateField('valid_from', e.target.value)}
                  className="w-full rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3 py-2 font-mono text-sm text-[#202420] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-semibold text-[#202420]">
                  Valid Until
                </label>
                <input
                  type="date"
                  value={form.valid_until}
                  onChange={(e) => updateField('valid_until', e.target.value)}
                  className="w-full rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3 py-2 font-mono text-sm text-[#202420] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-semibold text-[#202420]">
                  Optional Tags
                </label>
                <input
                  value={form.tags}
                  onChange={(e) => updateField('tags', e.target.value)}
                  placeholder="python, server"
                  className="w-full rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] px-3 py-2 text-sm text-[#202420] placeholder-[#7C827C] focus:border-[#625BF6] focus:bg-[#FFFFFF] focus:outline-none"
                />
              </div>
            </div>

            <div className="flex justify-end border-t border-[#E5E6DD] pt-4">
              <button
                type="submit"
                disabled={submitting || !form.source_id}
                className="inline-flex items-center gap-2 rounded-xl border border-[#202420] bg-[#D5F24B] px-5 py-2.5 text-sm font-semibold text-[#202420] shadow-[0_2px_0_#202420] transition hover:bg-[#cae83c] disabled:opacity-50"
              >
                <Save className="h-4 w-4" aria-hidden="true" />
                {submitting ? 'Saving Memory...' : 'Save Memory'}
              </button>
            </div>
          </form>

          <section className="rounded-2xl border border-[#D8DAD0] bg-[#FFFFFF] p-5 shadow-[0_2px_0_rgba(32,36,32,0.06)]">
            <div className="flex items-center gap-2 font-display text-sm font-bold text-[#202420]">
              <Database className="h-4 w-4 text-[#625BF6]" aria-hidden="true" />
              Persistence Result
            </div>

            {!savedMemory ? (
              <p className="mt-3 text-xs leading-relaxed text-[#525852]">
                Submit the manual structured memory form to store a record directly in
                Neo4j.
              </p>
            ) : (
              <div className="mt-4 space-y-3 text-xs">
                <div className="flex items-center gap-2 rounded-xl border border-[#202420]/20 bg-[#F4FBE0] p-3 font-semibold text-[#202420]">
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-[#202420]" aria-hidden="true" />
                  <span>Stored in Neo4j primary graph database.</span>
                </div>
                <dl className="space-y-2 rounded-xl border border-[#D8DAD0] bg-[#F7F7F2] p-3.5">
                  <div className="flex justify-between gap-2">
                    <dt className="text-[#525852]">Memory ID</dt>
                    <dd className="font-mono font-semibold text-[#625BF6]">{savedMemory.memory_id}</dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-[#525852]">Entity</dt>
                    <dd className="font-semibold text-[#202420]">{savedMemory.entity}</dd>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <dt className="text-[#525852]">Status</dt>
                    <dd>
                      <MemoryStatusBadge status={savedMemory.status} size="sm" />
                    </dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-[#525852]">Context</dt>
                    <dd className="font-mono text-[#625BF6]">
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
