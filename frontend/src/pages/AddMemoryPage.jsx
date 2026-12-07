import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  GitBranch,
  Loader2,
  Plus,
  RotateCcw,
  Save,
  Sparkles,
  Trash2,
} from 'lucide-react';
import ConfidenceBreakdown from '../components/ConfidenceBreakdown';
import MemoryStatusBadge from '../components/MemoryStatusBadge';
import PageHeader from '../components/PageHeader';
import DecisionBadge from '../components/common/DecisionBadge';
import { useToast } from '../components/common/ToastContext';
import {
  analyzeMemory,
  confirmMemoryAnalysis,
  createMemory,
  createSource,
  fetchEntities,
  fetchSources,
} from '../services/memoryService';
import {
  formatContextSummary,
  formatPropertyLabel,
  sanitizeClientError,
} from '../utils/formatters';
import { getDecisionStyle } from '../utils/phase4Formatters';

const DECISION_ACTIONS = ['ADD', 'UPDATE', 'MERGE', 'COEXIST', 'REPLACE', 'DISPUTE', 'FLAG', 'REJECT'];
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

const EXAMPLE_STATEMENTS = [
  {
    label: 'Temporal upgrade',
    text: 'Server A migrated from Python 3.10 to Python 3.12 in production on June 1, 2026.',
  },
  {
    label: 'Multi-fact + dependency',
    text: 'Server A uses Python 3.12 in production and PostgreSQL 16 for its database. Application X depends on Server A.',
  },
  {
    label: 'Context difference',
    text: 'Alice prefers Python for data engineering and Java for Android development.',
  },
  {
    label: 'Uncertain claim',
    text: 'I think Server A might use Python 3.11.',
  },
];

function makeIdempotencyKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `req-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function describeExpectedChange(fact) {
  const action = fact.apply_decision
    ? fact.selected_action || fact.decision?.recommended_action || 'ADD'
    : 'PENDING_REVIEW';
  const target = `${fact.entity} (${formatPropertyLabel(fact.property)}: ${fact.value})`;
  const ctx = (() => {
    try {
      return formatContextSummary(JSON.parse(fact.contextJson || '{}'));
    } catch {
      return 'General';
    }
  })();

  switch (action) {
    case 'ADD':
      return `Creates a new Current memory for ${target} in ${ctx} context.`;
    case 'UPDATE':
      return `Stores ${target} as Current in ${ctx} and preserves the previous version as Historical.`;
    case 'MERGE':
      return `Attaches this source as corroborating evidence to the existing matching memory without creating a duplicate.`;
    case 'COEXIST':
      return `Stores ${target} as active alongside existing memories under distinct ${ctx} scope.`;
    case 'REPLACE':
      return `Archives the prior active memory and replaces it with ${target} (requires confirmation checkbox).`;
    case 'DISPUTE':
      return `Preserves the existing memory as Current, marks this claim as Disputed, and opens a conflict for review.`;
    case 'REJECT':
      return `Records this claim as Rejected while leaving the authoritative memory unchanged.`;
    case 'FLAG':
      return `Saves ${target} as Pending Review for human verification.`;
    default:
      return `Saves ${target} as Pending Review for manual review later.`;
  }
}

export default function AddMemoryPage({ systemState }) {
  const { pushToast } = useToast();
  const [mode, setMode] = useState('ai'); // 'ai' | 'manual'
  const [sources, setSources] = useState([]);
  const [entities, setEntities] = useState([]);
  const [loadingRefs, setLoadingRefs] = useState(true);
  const [refsError, setRefsError] = useState(null);

  // Quick source creator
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

  // Natural Language mode state
  const [aiInput, setAiInput] = useState('');
  const [aiSourceId, setAiSourceId] = useState('');
  const [aiEffectiveDate, setAiEffectiveDate] = useState('');
  const [aiContextRows, setAiContextRows] = useState([]);
  const [showOptionalOptions, setShowOptionalOptions] = useState(false);

  const [analyzing, setAnalyzing] = useState(false);
  const [analyzeError, setAnalyzeError] = useState(null);
  const [analysisPreview, setAnalysisPreview] = useState(null);
  const [editableFacts, setEditableFacts] = useState([]);
  const [editableRels, setEditableRels] = useState([]);
  const [expandedDetails, setExpandedDetails] = useState({});
  const [editingFacts, setEditingFacts] = useState({});

  const [confirming, setConfirming] = useState(false);
  const [confirmError, setConfirmError] = useState(null);
  const [confirmResult, setConfirmResult] = useState(null);
  const [idempotencyKey, setIdempotencyKey] = useState('');

  // Manual Entry state (kept available cleanly)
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
  const [contextRows, setContextRows] = useState([{ key: 'environment', value: 'production' }]);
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
          'Could not connect to the primary memory store to load sources.'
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
    if (analyzing || !aiSourceId || !aiInput.trim()) return;
    setAnalyzeError(null);
    setConfirmError(null);
    setConfirmResult(null);
    setAnalysisPreview(null);
    setExpandedDetails({});
    setEditingFacts({});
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
          'Unable to analyze memory right now. Check service connectivity and try again.'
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
    setExpandedDetails({});
    setEditingFacts({});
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
    if (!analysisPreview || confirming) return;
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
            throw new Error(`Invalid context format on '${f.property || f.fact_id}'.`);
          }
          if (!f.entity.trim() || !f.property.trim() || !String(f.value).trim()) {
            throw new Error('Each selected fact requires entity, property, and value.');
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
        throw new Error('Select at least one fact or relationship to save.');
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
      pushToast({
        title: 'Memory updated',
        description: `Saved ${res.stored_memories.length} memory record(s).`,
        tone: 'success',
      });
      await Promise.all([loadReferences(), systemState?.refreshDashboard?.()]);
    } catch (err) {
      setConfirmError(
        err?.message && !err?.response
          ? err.message
          : sanitizeClientError(err, 'Failed to save memory.')
      );
    } finally {
      setConfirming(false);
    }
  }

  function handleDiscardPreview() {
    setAnalysisPreview(null);
    setEditableFacts([]);
    setEditableRels([]);
    setConfirmError(null);
    pushToast({
      title: 'Analysis discarded',
      description: 'No changes were written to memory.',
      tone: 'info',
    });
  }

  async function handleManualSubmit(e) {
    e.preventDefault();
    setSubmitError(null);
    setSavedMemory(null);

    if (form.valid_from && form.valid_until && form.valid_until <= form.valid_from) {
      setSubmitError('Valid Until must occur after Valid From.');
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
      pushToast({ title: 'Memory saved', tone: 'success' });
      await Promise.all([loadReferences(), systemState?.refreshDashboard?.()]);
    } catch (err) {
      setSubmitError(sanitizeClientError(err, 'Failed to save memory record.'));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <PageHeader
        title="Add Memory"
        subtitle="Enter information in plain language. MemoryMesh extracts facts, compares them with existing knowledge, and recommends the right memory operation for your approval."
        actions={
          <div className="inline-flex rounded-xl border border-[#1C201C]/12 bg-white p-1 text-xs font-medium">
            <button
              type="button"
              onClick={() => setMode('ai')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 transition ${
                mode === 'ai'
                  ? 'bg-[#625BF6] font-semibold text-white'
                  : 'text-[#4B524B] hover:text-[#1C201C]'
              }`}
            >
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              Natural Language
            </button>
            <button
              type="button"
              onClick={() => setMode('manual')}
              className={`rounded-lg px-3 py-1.5 transition ${
                mode === 'manual'
                  ? 'bg-[#1C201C] font-semibold text-white'
                  : 'text-[#4B524B] hover:text-[#1C201C]'
              }`}
            >
              Structured Entry
            </button>
          </div>
        }
      />

      {(refsError || (!loadingRefs && systemState?.dashboard?.database_available === false)) && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E76F51]/40 bg-orange-50 p-4 text-xs text-[#9F361C]">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E76F51]" aria-hidden="true" />
            <div>
              <p className="font-semibold text-[#1C201C]">Primary memory database unavailable</p>
              <p className="mt-0.5">
                {refsError ||
                  'Could not reach primary Neo4j storage to load sources or persist memories. You can test the complete pipeline in Live Demo.'}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={loadReferences}
              className="mm-btn-secondary rounded-lg px-3 py-1.5 text-xs font-semibold"
            >
              Retry
            </button>
            <Link
              to="/demo"
              className="mm-btn-primary rounded-lg px-3 py-1.5 text-xs font-semibold"
            >
              Try Live Demo
            </Link>
          </div>
        </div>
      )}

      {showSourceForm && (
        <form onSubmit={handleCreateSource} className="mm-card space-y-3 p-5">
          <div className="flex items-center justify-between">
            <h2 className="font-heading text-sm font-bold text-[#1C201C]">Add New Source</h2>
            <button
              type="button"
              onClick={() => setShowSourceForm(false)}
              className="text-xs font-medium text-[#6B726B] hover:text-[#1C201C]"
            >
              Close
            </button>
          </div>
          {sourceError && (
            <p className="rounded-lg border border-[#E76F51]/40 bg-orange-50 p-2.5 text-xs text-[#9F361C]">
              {sourceError}
            </p>
          )}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
            <input
              required
              value={sourceForm.source_name}
              onChange={(e) => setSourceForm((p) => ({ ...p, source_name: e.target.value }))}
              placeholder="Source name (e.g., Engineering Docs)"
              className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-xs text-[#1C201C] focus:border-[#625BF6] focus:bg-white focus:outline-none"
            />
            <select
              value={sourceForm.source_type}
              onChange={(e) => setSourceForm((p) => ({ ...p, source_type: e.target.value }))}
              className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-xs text-[#1C201C] focus:border-[#625BF6] focus:bg-white focus:outline-none"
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
              placeholder="Reliability (0–1)"
              className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 font-mono text-xs text-[#1C201C] focus:border-[#625BF6] focus:bg-white focus:outline-none"
            />
            <div className="flex items-center justify-between gap-3">
              <label className="flex items-center gap-2 text-xs font-medium text-[#1C201C]">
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
                className="mm-btn-primary rounded-xl px-4 py-2 text-xs font-semibold disabled:opacity-50"
              >
                {sourceSubmitting ? 'Saving...' : 'Save Source'}
              </button>
            </div>
          </div>
        </form>
      )}

      {mode === 'ai' ? (
        <div className="space-y-6">
          {/* Input Card */}
          <form onSubmit={handleAnalyze} className="mm-card-elevated space-y-4 p-6">
            <div>
              <label
                htmlFor="memory-input"
                className="mb-1.5 block font-heading text-sm font-semibold text-[#1C201C]"
              >
                What new information would you like MemoryMesh to remember?
              </label>
              <textarea
                id="memory-input"
                required
                rows={4}
                value={aiInput}
                onChange={(e) => setAiInput(e.target.value)}
                placeholder="e.g., Server A migrated from Python 3.10 to Python 3.12 in production on June 1, 2026."
                className="w-full rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-4 py-3 text-sm text-[#1C201C] placeholder:text-[#6B726B] focus:border-[#625BF6] focus:bg-white focus:outline-none"
              />
              <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                <span className="text-xs text-[#6B726B]">Examples:</span>
                {EXAMPLE_STATEMENTS.map((sample) => (
                  <button
                    key={sample.label}
                    type="button"
                    onClick={() => setAiInput(sample.text)}
                    className="rounded-lg border border-[#1C201C]/12 bg-[#F8F8F5] px-2.5 py-1 text-xs font-medium text-[#4B524B] transition hover:border-[#625BF6]/40 hover:bg-[#625BF6]/8 hover:text-[#625BF6]"
                  >
                    {sample.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <div className="mb-1.5 flex items-center justify-between">
                  <label
                    htmlFor="source-select"
                    className="text-xs font-semibold text-[#1C201C]"
                  >
                    Information Source
                  </label>
                  <button
                    type="button"
                    onClick={() => setShowSourceForm((v) => !v)}
                    className="inline-flex items-center gap-1 text-xs font-medium text-[#625BF6] hover:underline"
                  >
                    <Plus className="h-3 w-3" />
                    New Source
                  </button>
                </div>
                <select
                  id="source-select"
                  required
                  value={aiSourceId}
                  onChange={(e) => setAiSourceId(e.target.value)}
                  disabled={loadingRefs || sources.length === 0}
                  className="w-full rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2.5 text-xs text-[#1C201C] focus:border-[#625BF6] focus:bg-white focus:outline-none"
                >
                  {sources.length === 0 ? (
                    <option value="">No sources available</option>
                  ) : (
                    sources.map((src) => (
                      <option key={src.source_id} value={src.source_id}>
                        {src.source_name} ({src.verified ? 'Verified' : 'Unverified'})
                      </option>
                    ))
                  )}
                </select>
              </div>

              <div className="flex flex-col justify-end">
                <button
                  type="button"
                  onClick={() => setShowOptionalOptions((v) => !v)}
                  className="inline-flex w-fit items-center gap-1.5 rounded-lg px-2 py-2 text-xs font-medium text-[#4B524B] hover:bg-[#F2F2ED] hover:text-[#1C201C]"
                >
                  {showOptionalOptions ? (
                    <ChevronUp className="h-3.5 w-3.5" />
                  ) : (
                    <ChevronDown className="h-3.5 w-3.5" />
                  )}
                  Optional effective date or context
                </button>
              </div>
            </div>

            {showOptionalOptions && (
              <div className="grid grid-cols-1 gap-4 rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-[#4B524B]">
                    Effective Date
                  </label>
                  <input
                    type="date"
                    value={aiEffectiveDate}
                    onChange={(e) => setAiEffectiveDate(e.target.value)}
                    className="w-full rounded-xl border border-[#1C201C]/15 bg-white px-3 py-2 text-xs text-[#1C201C] focus:border-[#625BF6] focus:outline-none"
                  />
                </div>
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <label className="text-xs font-medium text-[#4B524B]">
                      Context Attributes
                    </label>
                    <button
                      type="button"
                      onClick={() =>
                        setAiContextRows((p) => [...p, { key: '', value: '' }])
                      }
                      className="text-xs font-medium text-[#625BF6] hover:underline"
                    >
                      + Add attribute
                    </button>
                  </div>
                  {aiContextRows.map((row, index) => (
                    <div key={index} className="flex items-center gap-2">
                      <input
                        value={row.key}
                        onChange={(e) =>
                          setAiContextRows((p) =>
                            p.map((r, i) => (i === index ? { ...r, key: e.target.value } : r))
                          )
                        }
                        placeholder="e.g., environment"
                        className="w-1/2 rounded-lg border border-[#1C201C]/15 bg-white px-2.5 py-1.5 text-xs"
                      />
                      <input
                        value={row.value}
                        onChange={(e) =>
                          setAiContextRows((p) =>
                            p.map((r, i) => (i === index ? { ...r, value: e.target.value } : r))
                          )
                        }
                        placeholder="e.g., production"
                        className="w-1/2 rounded-lg border border-[#1C201C]/15 bg-white px-2.5 py-1.5 text-xs"
                      />
                      <button
                        type="button"
                        onClick={() =>
                          setAiContextRows((p) => p.filter((_, i) => i !== index))
                        }
                        className="rounded-lg p-1.5 text-[#6B726B] hover:text-[#E76F51]"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#1C201C]/10 pt-4">
              <span className="text-xs text-[#6B726B]">
                Nothing is saved until you review and approve the recommended memory operation.
              </span>

              <div className="flex items-center gap-2.5">
                {(aiInput || analysisPreview) && (
                  <button
                    type="button"
                    onClick={handleResetAi}
                    disabled={analyzing || confirming}
                    className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2.5 text-xs font-medium"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Reset
                  </button>
                )}
                <button
                  type="submit"
                  disabled={analyzing || !aiSourceId || !aiInput.trim()}
                  className="mm-btn-primary inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {analyzing ? (
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  ) : (
                    <Sparkles className="h-4 w-4" aria-hidden="true" />
                  )}
                  {analyzing ? 'Understanding new information...' : 'Analyze Memory'}
                </button>
              </div>
            </div>
          </form>

          {/* Loading Indicator */}
          {analyzing && (
            <div className="mm-card flex items-center gap-3 p-6 text-sm text-[#4B524B]">
              <Loader2 className="h-5 w-5 animate-spin text-[#625BF6]" aria-hidden="true" />
              <div>
                <p className="font-heading font-semibold text-[#1C201C]">
                  Understanding new information &amp; checking for conflicts...
                </p>
                <p className="text-xs text-[#6B726B]">
                  Extracting structured facts, searching related memories, and evaluating memory policy.
                </p>
              </div>
            </div>
          )}

          {analyzeError && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E76F51]/40 bg-orange-50 p-4 text-xs text-[#9F361C]">
              <div className="flex items-start gap-2">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E76F51]" />
                <span>{analyzeError}</span>
              </div>
              <button
                type="button"
                onClick={handleAnalyze}
                className="mm-btn-secondary rounded-lg px-3 py-1.5 font-semibold"
              >
                Retry
              </button>
            </div>
          )}

          {confirmError && (
            <div className="flex items-start gap-2 rounded-xl border border-[#E76F51]/40 bg-orange-50 p-4 text-xs text-[#9F361C]">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E76F51]" />
              <span>{confirmError}</span>
            </div>
          )}

          {/* Confirmation Result */}
          {confirmResult && (
            <div className="mm-card space-y-3 border-emerald-200 bg-emerald-50/70 p-5 text-xs">
              <div className="flex items-center gap-2 font-heading text-sm font-bold text-emerald-900">
                <CheckCircle2 className="h-4 w-4 text-emerald-700" />
                <span>
                  Saved {confirmResult.stored_memories.length} memory record(s)
                  {confirmResult.stored_relationships.length > 0
                    ? ` and ${confirmResult.stored_relationships.length} relationship(s)`
                    : ''}.
                </span>
              </div>
              <div className="space-y-1.5">
                {confirmResult.stored_memories.map((m) => (
                  <div
                    key={m.memory_id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-200 bg-white px-3.5 py-2.5"
                  >
                    <span className="font-medium text-[#1C201C]">
                      {m.entity} · {formatPropertyLabel(m.property)}: <strong>{m.value}</strong>
                    </span>
                    <div className="flex items-center gap-2">
                      <span className="rounded-md bg-[#F8F8F5] px-2 py-0.5 text-[11px] text-[#4338CA]">
                        {formatContextSummary(m.context)}
                      </span>
                      <MemoryStatusBadge status={m.status} size="sm" />
                    </div>
                  </div>
                ))}
              </div>
              <div className="flex flex-wrap gap-2 pt-1">
                {confirmResult.stored_memories[0] && (
                  <Link
                    to={`/explorer?memory_id=${encodeURIComponent(confirmResult.stored_memories[0].memory_id)}`}
                    className="mm-btn-secondary rounded-lg px-3 py-1.5 font-semibold"
                  >
                    View in Memory Explorer
                  </Link>
                )}
                <Link
                  to="/ask"
                  className="mm-btn-primary rounded-lg px-3 py-1.5 font-semibold"
                >
                  Ask MemoryMesh
                </Link>
              </div>
            </div>
          )}

          {/* Analysis Review Card */}
          {analysisPreview && (
            <div className="space-y-5">
              {analysisPreview.warnings?.length > 0 && (
                <div className="space-y-1 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900">
                  {analysisPreview.warnings.map((w, i) => (
                    <p key={i} className="flex items-start gap-2">
                      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
                      <span>{w}</span>
                    </p>
                  ))}
                </div>
              )}

              {editableFacts.map((fact, idx) => {
                const dec = fact.decision;
                const activeAction = fact.apply_decision
                  ? fact.selected_action || dec?.recommended_action || 'ADD'
                  : 'FLAG';
                const actionStyle = getDecisionStyle(activeAction);
                const isDetailsOpen = Boolean(expandedDetails[idx]);
                const isEditing = Boolean(editingFacts[idx]);
                const parsedCtx = (() => {
                  try {
                    return JSON.parse(fact.contextJson || '{}');
                  } catch {
                    return {};
                  }
                })();

                return (
                  <article
                    key={fact.fact_id || idx}
                    className={`mm-card-elevated space-y-5 p-6 transition ${
                      fact.selected ? '' : 'opacity-60'
                    }`}
                  >
                    {/* Header with select checkbox + Recommended Operation */}
                    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#1C201C]/10 pb-4">
                      <label className="flex items-center gap-2.5 text-sm font-semibold text-[#1C201C]">
                        <input
                          type="checkbox"
                          checked={fact.selected}
                          onChange={(e) => updateFactField(idx, 'selected', e.target.checked)}
                          className="h-4 w-4 rounded accent-[#625BF6]"
                        />
                        <span>Candidate Memory {editableFacts.length > 1 ? `#${idx + 1}` : ''}</span>
                      </label>

                      <div className="flex items-center gap-2">
                        <span className="text-xs font-medium text-[#6B726B]">
                          Recommended Operation:
                        </span>
                        <DecisionBadge action={activeAction} showSummary />
                      </div>
                    </div>

                    {/* 1. Extracted Information */}
                    <div className="space-y-2">
                      <div className="flex items-center justify-between">
                        <h3 className="text-xs font-semibold uppercase tracking-wider text-[#6B726B]">
                          1. Extracted Information
                        </h3>
                        <button
                          type="button"
                          onClick={() =>
                            setEditingFacts((p) => ({ ...p, [idx]: !p[idx] }))
                          }
                          className="text-xs font-medium text-[#625BF6] hover:underline"
                        >
                          {isEditing ? 'Done editing' : 'Edit fields'}
                        </button>
                      </div>

                      {!isEditing ? (
                        <div className="grid grid-cols-1 gap-3 rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-4 sm:grid-cols-4">
                          <div>
                            <p className="text-[11px] text-[#6B726B]">Entity</p>
                            <p className="mt-0.5 font-heading text-sm font-bold text-[#1C201C]">
                              {fact.entity}
                            </p>
                          </div>
                          <div>
                            <p className="text-[11px] text-[#6B726B]">Property</p>
                            <p className="mt-0.5 text-sm font-medium text-[#1C201C]">
                              {formatPropertyLabel(fact.property)}
                            </p>
                          </div>
                          <div>
                            <p className="text-[11px] text-[#6B726B]">Value</p>
                            <p className="mt-0.5 text-sm font-semibold text-[#625BF6]">
                              {fact.value}
                            </p>
                          </div>
                          <div>
                            <p className="text-[11px] text-[#6B726B]">Context &amp; Effective Date</p>
                            <p className="mt-0.5 text-xs font-medium text-[#1C201C]">
                              {formatContextSummary(parsedCtx)}
                              {fact.valid_from ? ` · From ${fact.valid_from}` : ''}
                            </p>
                          </div>
                        </div>
                      ) : (
                        <div className="grid grid-cols-1 gap-3 rounded-xl border border-[#625BF6]/25 bg-[#F8F8F5] p-4 text-xs sm:grid-cols-3">
                          {fact.resolution?.candidates?.length > 0 && (
                            <div className="sm:col-span-3">
                              <label className="mb-1 block font-medium text-[#4B524B]">
                                Entity Match
                              </label>
                              <select
                                value={fact.entity_id || ''}
                                onChange={(e) =>
                                  handleSelectEntityCandidate(idx, e.target.value)
                                }
                                className="w-full rounded-lg border border-[#1C201C]/15 bg-white px-2.5 py-1.5"
                              >
                                <option value="">Create New Entity: "{fact.entity}"</option>
                                {fact.resolution.candidates.map((cand) => (
                                  <option key={cand.entity_id} value={cand.entity_id}>
                                    Existing: {cand.canonical_name}
                                  </option>
                                ))}
                              </select>
                            </div>
                          )}
                          <div>
                            <label className="mb-1 block font-medium text-[#4B524B]">Entity</label>
                            <input
                              value={fact.entity}
                              onChange={(e) => updateFactField(idx, 'entity', e.target.value)}
                              className="w-full rounded-lg border border-[#1C201C]/15 bg-white px-2.5 py-1.5"
                            />
                          </div>
                          <div>
                            <label className="mb-1 block font-medium text-[#4B524B]">Property</label>
                            <input
                              value={fact.property}
                              onChange={(e) => updateFactField(idx, 'property', e.target.value)}
                              className="w-full rounded-lg border border-[#1C201C]/15 bg-white px-2.5 py-1.5"
                            />
                          </div>
                          <div>
                            <label className="mb-1 block font-medium text-[#4B524B]">Value</label>
                            <input
                              value={fact.value}
                              onChange={(e) => updateFactField(idx, 'value', e.target.value)}
                              className="w-full rounded-lg border border-[#1C201C]/15 bg-white px-2.5 py-1.5"
                            />
                          </div>
                          <div>
                            <label className="mb-1 block font-medium text-[#4B524B]">Valid From</label>
                            <input
                              value={fact.valid_from}
                              onChange={(e) => updateFactField(idx, 'valid_from', e.target.value)}
                              placeholder="YYYY-MM-DD"
                              className="w-full rounded-lg border border-[#1C201C]/15 bg-white px-2.5 py-1.5"
                            />
                          </div>
                        </div>
                      )}
                    </div>

                    {/* 2. Relevant Existing Memories */}
                    <div className="space-y-2">
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-[#6B726B]">
                        2. Relevant Existing Memories ({fact.related_memories?.length || 0})
                      </h3>
                      {!fact.related_memories?.length ? (
                        <p className="rounded-xl border border-dashed border-[#1C201C]/15 bg-[#F8F8F5] px-4 py-3 text-xs text-[#6B726B]">
                          No existing related memories found.
                        </p>
                      ) : (
                        <div className="space-y-2">
                          {fact.related_memories.slice(0, 4).map((cand) => (
                            <div
                              key={cand.existing_memory_id}
                              className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] px-4 py-2.5 text-xs"
                            >
                              <div className="flex flex-wrap items-center gap-2">
                                <MemoryStatusBadge status={cand.existing_status} size="sm" />
                                <span className="rounded-md bg-white px-2 py-0.5 text-[11px] font-medium text-[#4338CA] ring-1 ring-[#1C201C]/10">
                                  {formatContextSummary(cand.existing_context)}
                                </span>
                                <span className="font-medium text-[#1C201C]">
                                  {cand.existing_entity} · {formatPropertyLabel(cand.existing_property)}:{' '}
                                  <strong>{cand.existing_value}</strong>
                                </span>
                              </div>
                              <span className="text-[#6B726B]">
                                Source: {cand.existing_source_name || cand.existing_source_id}
                              </span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    {/* 3 & 4. Recommended Operation & Plain-English Explanation */}
                    {dec && (
                      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                        <div className="rounded-xl border border-[#1C201C]/10 bg-white p-4">
                          <h3 className="text-xs font-semibold uppercase tracking-wider text-[#6B726B]">
                            3. Recommended Operation
                          </h3>
                          <div className="mt-2 flex items-center gap-2.5">
                            <DecisionBadge action={activeAction} />
                            <span className="text-xs font-medium text-[#1C201C]">
                              {actionStyle.description}
                            </span>
                          </div>
                        </div>

                        <div className="rounded-xl border border-[#1C201C]/10 bg-white p-4">
                          <h3 className="text-xs font-semibold uppercase tracking-wider text-[#6B726B]">
                            4. Plain-English Explanation
                          </h3>
                          <p className="mt-1.5 text-xs leading-relaxed text-[#1C201C]">
                            {dec.explanation}
                          </p>
                        </div>
                      </div>
                    )}

                    {/* 5. Expected Memory Changes */}
                    <div className="rounded-xl border border-[#625BF6]/20 bg-[#625BF6]/5 p-4">
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-[#625BF6]">
                        5. Expected Memory Changes
                      </h3>
                      <p className="mt-1 text-xs font-medium text-[#1C201C]">
                        {describeExpectedChange(fact)}
                      </p>
                      {dec?.affected_entities?.length > 0 && (
                        <p className="mt-1.5 text-xs text-[#9F361C]">
                          Dependent systems potentially affected:{' '}
                          {dec.affected_entities.map((e) => e.canonical_name).join(', ')}
                        </p>
                      )}
                    </div>

                    {/* 6. Approval / Operation Override Controls */}
                    {dec && (
                      <div className="space-y-3 rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-4 text-xs">
                        <div className="flex flex-wrap items-center justify-between gap-3">
                          <label className="inline-flex cursor-pointer items-center gap-2 font-medium text-[#1C201C]">
                            <input
                              type="checkbox"
                              checked={Boolean(fact.apply_decision)}
                              onChange={(e) =>
                                updateFactField(idx, 'apply_decision', e.target.checked)
                              }
                              className="accent-[#625BF6]"
                            />
                            Apply recommended memory operation on approval
                          </label>

                          {fact.apply_decision && (
                            <div className="flex items-center gap-2">
                              <span className="text-[#6B726B]">Operation:</span>
                              <select
                                value={fact.selected_action || dec.recommended_action}
                                onChange={(e) =>
                                  updateFactField(idx, 'selected_action', e.target.value)
                                }
                                className="rounded-lg border border-[#1C201C]/15 bg-white px-2.5 py-1 text-xs font-medium text-[#1C201C]"
                              >
                                {DECISION_ACTIONS.map((op) => (
                                  <option key={op} value={op}>
                                    {op}
                                    {op === dec.recommended_action ? ' (Recommended)' : ''}
                                  </option>
                                ))}
                              </select>
                            </div>
                          )}
                        </div>

                        {fact.apply_decision && activeAction === 'REPLACE' && (
                          <label className="flex cursor-pointer items-start gap-2 rounded-lg border border-[#E76F51]/40 bg-orange-50 p-2.5 text-[#9F361C]">
                            <input
                              type="checkbox"
                              checked={Boolean(fact.confirm_replace)}
                              onChange={(e) =>
                                updateFactField(idx, 'confirm_replace', e.target.checked)
                              }
                              className="mt-0.5 accent-[#E76F51]"
                            />
                            <span>
                              <strong>Confirm Replacement:</strong> Archive the existing active
                              record and replace it with this corrected memory.
                            </span>
                          </label>
                        )}
                      </div>
                    )}

                    {/* Expandable "View Analysis Details" (Technical details hidden by default) */}
                    <div className="border-t border-[#1C201C]/10 pt-3">
                      <button
                        type="button"
                        onClick={() =>
                          setExpandedDetails((p) => ({ ...p, [idx]: !p[idx] }))
                        }
                        aria-expanded={isDetailsOpen}
                        className="inline-flex items-center gap-1.5 text-xs font-medium text-[#6B726B] hover:text-[#1C201C]"
                      >
                        {isDetailsOpen ? (
                          <ChevronUp className="h-3.5 w-3.5" />
                        ) : (
                          <ChevronDown className="h-3.5 w-3.5" />
                        )}
                        View Analysis Details
                      </button>

                      {isDetailsOpen && (
                        <div className="mt-3 space-y-3 rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-4 text-xs">
                          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3 font-mono text-[11px]">
                            <div>
                              <span className="text-[#6B726B]">Analysis ID: </span>
                              <span className="text-[#1C201C]">{analysisPreview.analysis_id}</span>
                            </div>
                            <div>
                              <span className="text-[#6B726B]">Fact ID: </span>
                              <span className="text-[#1C201C]">{fact.fact_id}</span>
                            </div>
                            <div>
                              <span className="text-[#6B726B]">Latency: </span>
                              <span className="text-[#1C201C]">{analysisPreview.processing_time_ms} ms</span>
                            </div>
                            <div>
                              <span className="text-[#6B726B]">Entity Match: </span>
                              <span className="text-[#1C201C]">{fact.resolution?.match_type || 'none'}</span>
                            </div>
                            <div>
                              <span className="text-[#6B726B]">Assertion: </span>
                              <span className="text-[#1C201C]">{fact.assertion_type}</span>
                            </div>
                            <div>
                              <span className="text-[#6B726B]">Precision: </span>
                              <span className="text-[#1C201C]">{fact.temporal_precision}</span>
                            </div>
                          </div>

                          {dec?.confidence && (
                            <ConfidenceBreakdown confidence={dec.confidence} compact />
                          )}

                          {dec?.reason_codes?.length > 0 && (
                            <div className="flex flex-wrap gap-1.5">
                              {dec.reason_codes.map((c) => (
                                <span
                                  key={c}
                                  className="rounded border border-[#1C201C]/12 bg-white px-2 py-0.5 font-mono text-[10px] text-[#4B524B]"
                                >
                                  {c}
                                </span>
                              ))}
                            </div>
                          )}

                          {fact.related_memories?.length > 0 && (
                            <div className="space-y-1">
                              <p className="font-semibold text-[#4B524B]">Semantic Similarity Scores</p>
                              {fact.related_memories.map((cand) => (
                                <div
                                  key={cand.existing_memory_id}
                                  className="flex justify-between font-mono text-[11px] text-[#4B524B]"
                                >
                                  <span>
                                    {cand.existing_memory_id} ({cand.classification})
                                  </span>
                                  <span>{Number(cand.semantic_similarity).toFixed(4)}</span>
                                </div>
                              ))}
                            </div>
                          )}

                          <div>
                            <p className="mb-1 font-semibold text-[#4B524B]">Context Payload</p>
                            <pre className="overflow-x-auto rounded-lg border border-[#1C201C]/10 bg-white p-2 font-mono text-[11px] text-[#1C201C]">
                              {fact.contextJson}
                            </pre>
                          </div>
                        </div>
                      )}
                    </div>
                  </article>
                );
              })}

              {/* Extracted Relationships */}
              {editableRels.length > 0 && (
                <div className="mm-card space-y-2 p-4 text-xs">
                  <div className="flex items-center gap-2 font-semibold text-[#1C201C]">
                    <GitBranch className="h-4 w-4 text-[#625BF6]" />
                    Detected Relationships
                  </div>
                  {editableRels.map((rel, rIdx) => (
                    <label key={rel.rel_key} className="flex items-center gap-2.5 text-[#1C201C]">
                      <input
                        type="checkbox"
                        checked={rel.selected}
                        onChange={(e) =>
                          setEditableRels((p) =>
                            p.map((item, i) =>
                              i === rIdx ? { ...item, selected: e.target.checked } : item
                            )
                          )
                        }
                        className="accent-[#625BF6]"
                      />
                      <span className="font-medium">{rel.source_entity}</span>
                      <span className="rounded bg-[#625BF6]/10 px-2 py-0.5 font-mono text-[11px] text-[#625BF6]">
                        {rel.relationship_type}
                      </span>
                      <span className="font-medium">{rel.target_entity}</span>
                    </label>
                  ))}
                </div>
              )}

              {/* Approval / Rejection Action Bar */}
              <div className="flex flex-wrap items-center justify-end gap-3">
                <button
                  type="button"
                  disabled={confirming}
                  onClick={handleDiscardPreview}
                  className="mm-btn-secondary rounded-xl px-4 py-2.5 text-xs font-semibold text-[#9F361C] hover:border-[#E76F51]/40 hover:bg-orange-50"
                >
                  Discard
                </button>
                <button
                  type="button"
                  disabled={confirming}
                  onClick={handleConfirmAndSave}
                  className="mm-btn-primary inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold disabled:opacity-50"
                >
                  {confirming ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Save className="h-4 w-4" />
                  )}
                  {confirming ? 'Saving...' : 'Approve & Apply'}
                </button>
              </div>
            </div>
          )}
        </div>
      ) : (
        /* Structured Entry Mode */
        <form onSubmit={handleManualSubmit} className="mm-card space-y-4 p-6">
          {submitError && (
            <div className="rounded-xl border border-[#E76F51]/40 bg-orange-50 p-3 text-xs text-[#9F361C]">
              {submitError}
            </div>
          )}
          {savedMemory && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs font-medium text-emerald-800">
              Saved memory for {savedMemory.entity} ({formatPropertyLabel(savedMemory.property)}:{' '}
              {savedMemory.value}).
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-semibold text-[#1C201C]">
              Statement *
            </label>
            <textarea
              required
              rows={2}
              value={form.raw_text}
              onChange={(e) => setForm((p) => ({ ...p, raw_text: e.target.value }))}
              placeholder="e.g., Server A uses Python 3.12 in production."
              className="w-full rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-sm focus:border-[#625BF6] focus:bg-white focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-[#1C201C]">Entity *</label>
              <input
                required
                list="entity-suggestions"
                value={form.entity}
                onChange={(e) => setForm((p) => ({ ...p, entity: e.target.value }))}
                placeholder="e.g., Server A"
                className="w-full rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-sm focus:border-[#625BF6] focus:bg-white focus:outline-none"
              />
              <datalist id="entity-suggestions">
                {entities.map((ent) => (
                  <option key={ent.entity_id} value={ent.canonical_name} />
                ))}
              </datalist>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[#1C201C]">Entity Type</label>
              <input
                value={form.entity_type}
                onChange={(e) => setForm((p) => ({ ...p, entity_type: e.target.value }))}
                className="w-full rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-sm focus:border-[#625BF6] focus:bg-white focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[#1C201C]">Property *</label>
              <input
                required
                value={form.property}
                onChange={(e) => setForm((p) => ({ ...p, property: e.target.value }))}
                placeholder="e.g., python_version"
                className="w-full rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-sm focus:border-[#625BF6] focus:bg-white focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[#1C201C]">Value *</label>
              <input
                required
                value={form.value}
                onChange={(e) => setForm((p) => ({ ...p, value: e.target.value }))}
                placeholder="e.g., 3.12"
                className="w-full rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-sm focus:border-[#625BF6] focus:bg-white focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[#1C201C]">Source *</label>
              <select
                required
                value={form.source_id}
                onChange={(e) => setForm((p) => ({ ...p, source_id: e.target.value }))}
                className="w-full rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-sm"
              >
                {sources.map((src) => (
                  <option key={src.source_id} value={src.source_id}>
                    {src.source_name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[#1C201C]">Status</label>
              <select
                value={form.status}
                onChange={(e) => setForm((p) => ({ ...p, status: e.target.value }))}
                className="w-full rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-sm"
              >
                {MEMORY_STATUSES.map((st) => (
                  <option key={st} value={st}>
                    {st}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[#1C201C]">Data Type</label>
              <select
                value={form.data_type}
                onChange={(e) => setForm((p) => ({ ...p, data_type: e.target.value }))}
                className="w-full rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-sm"
              >
                {DATA_TYPES.map((dt) => (
                  <option key={dt} value={dt}>
                    {dt}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block text-xs font-semibold text-[#1C201C]">Valid From</label>
                <input
                  type="date"
                  value={form.valid_from}
                  onChange={(e) => setForm((p) => ({ ...p, valid_from: e.target.value }))}
                  className="w-full rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-2.5 py-2 text-xs"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-[#1C201C]">Valid Until</label>
                <input
                  type="date"
                  value={form.valid_until}
                  onChange={(e) => setForm((p) => ({ ...p, valid_until: e.target.value }))}
                  className="w-full rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-2.5 py-2 text-xs"
                />
              </div>
            </div>
          </div>

          <div className="flex justify-end border-t border-[#1C201C]/10 pt-4">
            <button
              type="submit"
              disabled={submitting || !form.source_id}
              className="mm-btn-primary inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold disabled:opacity-50"
            >
              <Save className="h-4 w-4" />
              {submitting ? 'Saving...' : 'Save Memory'}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
