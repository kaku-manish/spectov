import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import {
  CheckCircle2,
  FlaskConical,
  HelpCircle,
  Play,
  RotateCcw,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import PageHeader from '../components/PageHeader';
import ConfidenceBreakdown from '../components/ConfidenceBreakdown';
import MemoryStatusBadge from '../components/MemoryStatusBadge';
import ConfirmationDialog from '../components/common/ConfirmationDialog';
import DecisionBadge from '../components/common/DecisionBadge';
import ErrorState from '../components/common/ErrorState';
import EvidenceCard from '../components/common/EvidenceCard';
import GraphLegend from '../components/common/GraphLegend';
import LoadingSkeleton from '../components/common/LoadingSkeleton';
import TimelineEvent from '../components/common/TimelineEvent';
import { useToast } from '../components/common/ToastContext';
import {
  analyzeDemoMemory,
  askDemoQuestion,
  confirmDemoMemory,
  createDemoSession,
  getDemoSession,
  resetDemoSession,
} from '../services/phase6Service';
import { formatDateTime } from '../utils/formatters';
import { formatErrorDetails } from '../utils/phase6Helpers';

const STORAGE_KEY = 'memorymesh_live_demo_session_id';

function buildFlowLayout(graph) {
  const rawNodes = graph?.nodes || [];
  const rawEdges = graph?.edges || [];

  const nodes = rawNodes.slice(0, 80).map((node, index) => {
    const col = index % 4;
    const row = Math.floor(index / 4);
    const borderColor =
      node.node_type === 'Entity'
        ? '#22d3ee'
        : node.node_type === 'Conflict'
        ? '#f59e0b'
        : node.node_type === 'MemoryDecision'
        ? '#a855f7'
        : node.status === 'current'
        ? '#22c55e'
        : node.status === 'historical'
        ? '#3b82f6'
        : node.status === 'disputed'
        ? '#f59e0b'
        : '#64748b';

    return {
      id: node.id,
      position: { x: 40 + col * 240, y: 30 + row * 120 },
      data: {
        label: `${node.node_type}: ${node.label}`,
      },
      style: {
        background: '#111d30',
        color: '#f1f5f9',
        border: `1.5px solid ${borderColor}`,
        borderRadius: 10,
        fontSize: 11,
        padding: '8px 10px',
        width: 210,
      },
    };
  });

  const nodeIds = new Set(nodes.map((n) => n.id));
  const edges = rawEdges
    .filter((e) => nodeIds.has(e.source) && nodeIds.has(e.target))
    .slice(0, 140)
    .map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      label: e.relationship_type || e.label,
      style: {
        stroke:
          e.relationship_type === 'CONTRADICTS'
            ? '#ef4444'
            : e.relationship_type === 'SUPERSEDES'
            ? '#3b82f6'
            : e.relationship_type === 'DEPENDS_ON'
            ? '#a855f7'
            : '#475569',
        strokeWidth: 1.5,
      },
      labelStyle: { fill: '#94a3b8', fontSize: 10 },
    }));

  return { nodes, edges };
}

export default function LiveDemoPage() {
  const { pushToast } = useToast();
  const [session, setSession] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busyStep, setBusyStep] = useState(null);
  const [error, setError] = useState(null);
  const [resetOpen, setResetOpen] = useState(false);
  const [resetting, setResetting] = useState(false);

  const [activeTab, setActiveTab] = useState('graph');
  const [pendingAnalyze, setPendingAnalyze] = useState(null);
  const [pendingStepSpec, setPendingStepSpec] = useState(null);
  const [lastAskResult, setLastAskResult] = useState(null);
  const [completedStepNums, setCompletedStepNums] = useState([]);

  // Custom sandbox controls
  const [customMode, setCustomMode] = useState('ingest');
  const [customInput, setCustomInput] = useState('');
  const [customSourceId, setCustomSourceId] = useState('DEMO-SRC-DEPLOY');

  const initSession = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const savedId = window.sessionStorage.getItem(STORAGE_KEY);
      if (savedId) {
        try {
          const existing = await getDemoSession(savedId);
          setSession(existing);
          setLoading(false);
          return;
        } catch {
          window.sessionStorage.removeItem(STORAGE_KEY);
        }
      }
      const created = await createDemoSession('Interactive Live Demo Session');
      window.sessionStorage.setItem(STORAGE_KEY, created.session_id);
      setSession(created);
    } catch (err) {
      setError(formatErrorDetails(err, 'Failed to initialize isolated demo session.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    initSession();
  }, [initSession]);

  const refreshSession = useCallback(async (sid) => {
    const snap = await getDemoSession(sid);
    setSession(snap);
    return snap;
  }, []);

  const handleAnalyzeStep = async (step) => {
    if (!session) return;
    setBusyStep(step.step_number);
    setError(null);
    try {
      const res = await analyzeDemoMemory(session.session_id, {
        text: step.statement_or_question,
        source_id: step.recommended_source_id || 'DEMO-SRC-DEPLOY',
        effective_date: step.effective_date || null,
        context: step.context || {},
        step_number: step.step_number,
        expected_action: step.expected_label,
      });
      setPendingAnalyze(res);
      setPendingStepSpec(step);
      await refreshSession(session.session_id);
      pushToast({
        title: step.step_number ? `Analyzed Step ${step.step_number}` : 'Analyzed Custom Fact',
        description: `Extraction mode: ${res.extraction_mode}. Inspect Stage 2 reasoning preview below and confirm.`,
        tone: 'info',
      });
    } catch (err) {
      const msg = formatErrorDetails(err, 'Analysis failed inside demo session.');
      setError(msg);
      pushToast({ title: 'Demo analysis failed', description: msg, tone: 'error' });
    } finally {
      setBusyStep(null);
    }
  };

  const handleConfirmPending = async () => {
    if (!session || !pendingAnalyze?.preview) return;
    const preview = pendingAnalyze.preview;
    const stepNum = pendingStepSpec?.step_number ?? null;
    setBusyStep(stepNum || 'confirm');
    setError(null);
    try {
      const facts = (preview.extracted_facts || []).map((f, idx) => {
        const matchedDec = preview.decisions?.[idx];
        const validUntil = f.valid_until || null;
        let validFrom =
          f.valid_from || (!validUntil && pendingStepSpec?.effective_date ? pendingStepSpec.effective_date : null);
        if (validFrom && validUntil && validUntil <= validFrom) {
          validFrom = null;
        }
        return {
          fact_id: f.fact_id,
          entity: f.entity,
          entity_type: f.entity_type || 'concept',
          property: f.property,
          value: f.value,
          previous_value: f.previous_value || null,
          context: f.context || pendingStepSpec?.context || {},
          valid_from: validFrom,
          valid_until: validUntil,
          temporal_expression: f.temporal_expression || null,
          temporal_precision: f.temporal_precision || 'none',
          assertion_type: f.assertion_type || 'affirmed',
          raw_text: f.raw_text || preview.input_text,
          status: 'pending_review',
          apply_decision: true,
          decision_id: matchedDec?.decision_id || null,
        };
      });

      const res = await confirmDemoMemory(session.session_id, {
        analysis_id: preview.analysis_id,
        idempotency_key: `demo-confirm-${preview.analysis_id}`,
        source_id: preview.source_id,
        facts,
        relationships: preview.extracted_relationships || [],
        step_number: stepNum,
        expected_action: pendingStepSpec?.expected_label || null,
      });

      setPendingAnalyze(null);
      setPendingStepSpec(null);
      if (stepNum) {
        setCompletedStepNums((prev) => Array.from(new Set([...prev, stepNum])));
      }
      await refreshSession(session.session_id);
      pushToast({
        title: `Executed ${res.actual_actions.join(', ')}`,
        description:
          res.matched_expected === false
            ? `Policy actually executed ${res.actual_actions.join(', ')} (reported transparently).`
            : 'Isolated demo graph & vector index synchronized.',
        tone: 'success',
      });
    } catch (err) {
      const msg = formatErrorDetails(err, 'Confirm step failed.');
      setError(msg);
      pushToast({ title: 'Confirmation failed', description: msg, tone: 'error' });
    } finally {
      setBusyStep(null);
    }
  };

  const handleAskStep = async (step) => {
    if (!session) return;
    setBusyStep(step.step_number);
    setError(null);
    try {
      const res = await askDemoQuestion(session.session_id, {
        question: step.statement_or_question,
        context_override: Object.keys(step.context || {}).length > 0 ? step.context : null,
        step_number: step.step_number,
        expected_answer: step.expected_label,
      });
      setLastAskResult(res);
      setCompletedStepNums((prev) => Array.from(new Set([...prev, step.step_number])));
      await refreshSession(session.session_id);
      pushToast({
        title: `Answered Step ${step.step_number}`,
        description: `${res.answer_response.selected_memories?.length || 0} cited evidence memories retrieved.`,
        tone: 'success',
      });
    } catch (err) {
      const msg = formatErrorDetails(err, 'Demo question failed.');
      setError(msg);
      pushToast({ title: 'Demo QA failed', description: msg, tone: 'error' });
    } finally {
      setBusyStep(null);
    }
  };

  const handleCustomSubmit = async (e) => {
    e.preventDefault();
    if (!customInput.trim() || !session) return;
    if (customMode === 'ingest') {
      await handleAnalyzeStep({
        step_number: null,
        statement_or_question: customInput.trim(),
        recommended_source_id: customSourceId,
        context: {},
        effective_date: null,
        expected_label: null,
      });
    } else {
      setBusyStep('custom-ask');
      try {
        const res = await askDemoQuestion(session.session_id, {
          question: customInput.trim(),
        });
        setLastAskResult(res);
        await refreshSession(session.session_id);
      } catch (err) {
        setError(formatErrorDetails(err, 'Custom demo query failed.'));
      } finally {
        setBusyStep(null);
      }
    }
  };

  const handleReset = async () => {
    if (!session) return;
    setResetting(true);
    try {
      const fresh = await resetDemoSession(session.session_id);
      setSession(fresh);
      setPendingAnalyze(null);
      setPendingStepSpec(null);
      setLastAskResult(null);
      setCompletedStepNums([]);
      setResetOpen(false);
      pushToast({
        title: 'Demo session reset',
        description: 'Isolated demo namespace cleared. Primary Neo4j and ChromaDB untouched.',
        tone: 'info',
      });
    } catch (err) {
      setError(formatErrorDetails(err, 'Failed to reset demo session.'));
    } finally {
      setResetting(false);
    }
  };

  const flowData = useMemo(() => buildFlowLayout(session?.graph), [session?.graph]);

  if (loading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Interactive Live Demo Lab" />
        <LoadingSkeleton variant="cards" rows={4} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Interactive Live Demo Lab"
        subtitle="Walk through end-to-end extraction, Phase 4 conflict reasoning, temporal versioning, and grounded QA in a strictly isolated per-session namespace."
        badge={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-500/35 bg-cyan-500/15 px-3 py-1 text-xs font-medium text-cyan-200">
            <ShieldCheck className="h-3.5 w-3.5 text-cyan-400" aria-hidden="true" />
            Isolated Session: {session?.session_id}
          </span>
        }
        actions={
          <button
            type="button"
            onClick={() => setResetOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-amber-500/35 bg-amber-500/10 px-4 py-2 text-xs font-medium text-amber-200 hover:bg-amber-500/20"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Reset Demo Session</span>
          </button>
        }
      />

      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-cyan-500/25 bg-[#0d1c2e] px-4 py-2.5 text-xs text-cyan-100">
        <span className="flex items-center gap-2">
          <FlaskConical className="h-4 w-4 text-cyan-400" aria-hidden="true" />
          <span>
            <strong>Isolation Guaranteed:</strong> This sandbox uses temporary in-memory graph state
            + an isolated ChromaDB namespace. Resetting clears ONLY this demo session — real Neo4j
            and primary ChromaDB memories remain completely untouched.
          </span>
        </span>
        <span className="font-mono text-[11px] text-cyan-300">
          Steps Completed: {completedStepNums.length} / {session?.guided_steps?.length || 8}
        </span>
      </div>

      {error && <ErrorState title="Demo action error" message={error} />}

      {/* Live Demo Session Telemetry Cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <div className="rounded-xl border border-[#253247] bg-[#111d30] p-3.5">
          <p className="text-[11px] uppercase tracking-wider text-slate-400">Memories</p>
          <p className="mt-1 font-mono text-xl font-bold text-white">
            {session?.counts?.total_memories ?? 0}
          </p>
        </div>
        <div className="rounded-xl border border-[#253247] bg-[#111d30] p-3.5">
          <p className="text-[11px] uppercase tracking-wider text-slate-400">Current Active</p>
          <p className="mt-1 font-mono text-xl font-bold text-emerald-400">
            {session?.counts?.current_memories ?? 0}
          </p>
        </div>
        <div className="rounded-xl border border-[#253247] bg-[#111d30] p-3.5">
          <p className="text-[11px] uppercase tracking-wider text-slate-400">Historical</p>
          <p className="mt-1 font-mono text-xl font-bold text-blue-400">
            {session?.counts?.historical_memories ?? 0}
          </p>
        </div>
        <div className="rounded-xl border border-[#253247] bg-[#111d30] p-3.5">
          <p className="text-[11px] uppercase tracking-wider text-slate-400">Open Conflicts</p>
          <p className="mt-1 font-mono text-xl font-bold text-amber-400">
            {session?.counts?.open_conflicts ?? 0}
          </p>
        </div>
        <div className="rounded-xl border border-[#253247] bg-[#111d30] p-3.5">
          <p className="text-[11px] uppercase tracking-wider text-slate-400">Decisions</p>
          <p className="mt-1 font-mono text-xl font-bold text-purple-400">
            {session?.counts?.total_decisions ?? 0}
          </p>
        </div>
        <div className="rounded-xl border border-[#253247] bg-[#111d30] p-3.5">
          <p className="text-[11px] uppercase tracking-wider text-slate-400">Sources</p>
          <p className="mt-1 font-mono text-xl font-bold text-cyan-300">
            {session?.sources?.length ?? 0}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* LEFT COLUMN: 8-Step Guided Scenario & Custom Interactive Controls */}
        <div className="space-y-4 xl:col-span-5">
          {/* Pending Analysis Preview & Confirmation */}
          {pendingAnalyze?.preview && (
            <div className="rounded-2xl border border-cyan-500/45 bg-[#0d1c2e] p-4 space-y-3 shadow-lg shadow-cyan-500/10">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-cyan-300">
                  Stage 2 Reasoning Preview ({pendingAnalyze.extraction_mode})
                </h3>
                {pendingAnalyze.preview.decisions?.[0]?.recommended_action && (
                  <DecisionBadge
                    action={pendingAnalyze.preview.decisions[0].recommended_action}
                    size="sm"
                  />
                )}
              </div>

              {(pendingAnalyze.preview.extracted_facts || []).map((f) => (
                <div
                  key={f.fact_id}
                  className="rounded-xl border border-[#253247] bg-[#080f1e]/90 p-3 text-xs space-y-1"
                >
                  <p className="font-semibold text-white">
                    {f.entity} · <span className="text-cyan-300">{f.property}</span> ={' '}
                    <span className="text-emerald-300">{f.value}</span>
                  </p>
                  <p className="text-[11px] text-slate-400">
                    Context: {JSON.stringify(f.context || {})} · Effective: {f.valid_from || 'Now'}
                  </p>
                </div>
              ))}

              {pendingAnalyze.preview.decisions?.[0] && (
                <div className="space-y-2 rounded-xl border border-[#253247] bg-[#111d30] p-3 text-xs">
                  <p className="text-slate-200">
                    {pendingAnalyze.preview.decisions[0].explanation}
                  </p>
                  {pendingAnalyze.preview.decisions[0].confidence && (
                    <ConfidenceBreakdown
                      confidence={pendingAnalyze.preview.decisions[0].confidence}
                      compact
                    />
                  )}
                </div>
              )}

              <div className="flex items-center justify-end gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setPendingAnalyze(null);
                    setPendingStepSpec(null);
                  }}
                  className="rounded-lg border border-[#253247] px-3 py-1.5 text-xs text-slate-300 hover:text-white"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={Boolean(busyStep)}
                  onClick={handleConfirmPending}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
                >
                  <Play className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Confirm &amp; Apply</span>
                </button>
              </div>
            </div>
          )}

          <div className="rounded-2xl border border-[#253247] bg-[#111d30] p-4 space-y-3">
            <h2 className="text-sm font-semibold text-white">Guided 8-Step Walkthrough</h2>
            <p className="text-xs text-slate-400">
              Each step invokes real extraction, reasoning, and retrieval services without hardcoded outcomes.
            </p>

            <div className="space-y-2.5 max-h-[540px] overflow-y-auto pr-1">
              {(session?.guided_steps || []).map((step) => {
                const isDone = completedStepNums.includes(step.step_number);
                const isAnalyzingThis =
                  pendingStepSpec?.step_number === step.step_number && pendingAnalyze;
                const isBusy = busyStep === step.step_number;

                return (
                  <div
                    key={step.step_number}
                    className={`rounded-xl border p-3.5 transition-colors ${
                      isAnalyzingThis
                        ? 'border-cyan-500/60 bg-cyan-500/10'
                        : isDone
                        ? 'border-emerald-500/35 bg-[#0d1f1e]/50'
                        : 'border-[#253247] bg-[#080f1e]/80'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="text-xs font-semibold text-white">{step.title}</span>
                          {isDone && (
                            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
                          )}
                        </div>
                        <p className="mt-1 font-mono text-[11px] text-cyan-200">
                          “{step.statement_or_question}”
                        </p>
                      </div>
                      <span className="shrink-0 rounded border border-[#253247] bg-[#111d30] px-2 py-0.5 font-mono text-[10px] text-slate-300">
                        {step.expected_label}
                      </span>
                    </div>

                    <p className="mt-1.5 text-[11px] text-slate-400">{step.explanation}</p>

                    <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
                      <span className="text-[10px] text-slate-500">
                        {step.recommended_source_label || 'Hybrid Query Engine'}
                      </span>

                      {step.step_type === 'ingest' ? (
                        <button
                          type="button"
                          disabled={Boolean(busyStep)}
                          onClick={() => handleAnalyzeStep(step)}
                          className="inline-flex items-center gap-1 rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3 py-1 text-[11px] font-medium text-cyan-200 hover:bg-cyan-500/25 disabled:opacity-50"
                        >
                          <Sparkles className="h-3 w-3" aria-hidden="true" />
                          <span>{isBusy ? 'Analyzing...' : 'Analyze Step'}</span>
                        </button>
                      ) : (
                        <button
                          type="button"
                          disabled={Boolean(busyStep)}
                          onClick={() => handleAskStep(step)}
                          className="inline-flex items-center gap-1 rounded-lg border border-purple-500/40 bg-purple-500/15 px-3 py-1 text-[11px] font-medium text-purple-200 hover:bg-purple-500/25 disabled:opacity-50"
                        >
                          <HelpCircle className="h-3 w-3" aria-hidden="true" />
                          <span>{isBusy ? 'Retrieving...' : 'Ask Step'}</span>
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Custom Free-Form Input */}
          <form
            onSubmit={handleCustomSubmit}
            className="rounded-2xl border border-[#253247] bg-[#111d30] p-4 space-y-3"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold text-white">Custom Sandbox Input</h3>
              <div className="flex rounded-lg border border-[#253247] bg-[#080f1e] p-0.5 text-[11px]">
                <button
                  type="button"
                  onClick={() => setCustomMode('ingest')}
                  className={`rounded-md px-2.5 py-1 ${
                    customMode === 'ingest' ? 'bg-cyan-500/20 text-cyan-200' : 'text-slate-400'
                  }`}
                >
                  Add Fact
                </button>
                <button
                  type="button"
                  onClick={() => setCustomMode('ask')}
                  className={`rounded-md px-2.5 py-1 ${
                    customMode === 'ask' ? 'bg-purple-500/20 text-purple-200' : 'text-slate-400'
                  }`}
                >
                  Ask Sandbox
                </button>
              </div>
            </div>

            {customMode === 'ingest' && (
              <select
                value={customSourceId}
                onChange={(e) => setCustomSourceId(e.target.value)}
                aria-label="Custom sandbox source"
                className="w-full rounded-lg border border-[#253247] bg-[#080f1e] px-3 py-1.5 text-xs text-slate-200"
              >
                {(session?.sources || []).map((s) => (
                  <option key={s.source_id} value={s.source_id}>
                    {s.source_name} ({s.verified ? 'Verified' : 'Unverified'} ·{' '}
                    {s.reliability_score})
                  </option>
                ))}
              </select>
            )}

            <div className="flex gap-2">
              <input
                value={customInput}
                onChange={(e) => setCustomInput(e.target.value)}
                placeholder={
                  customMode === 'ingest'
                    ? 'e.g., Server Demo uses PostgreSQL 16 in production.'
                    : 'Ask any question about the demo graph...'
                }
                className="flex-1 rounded-lg border border-[#253247] bg-[#080f1e] px-3 py-2 text-xs text-white placeholder:text-slate-500 focus:border-cyan-500 focus:outline-none"
              />
              <button
                type="submit"
                disabled={Boolean(busyStep) || !customInput.trim()}
                className="rounded-lg bg-cyan-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-cyan-500 disabled:opacity-50"
              >
                Run
              </button>
            </div>
          </form>
        </div>

        {/* RIGHT COLUMN: Live Answer + Live Reactive Graph, Timeline, Decisions, Trace */}
        <div className="space-y-4 xl:col-span-7">
          {lastAskResult?.answer_response && (
            <div className="rounded-2xl border border-purple-500/35 bg-[#111d30] p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-semibold text-white">
                  Grounded Answer Output ({lastAskResult.answer_response.answer_mode})
                </h2>
                <span className="rounded bg-[#172438] px-2 py-0.5 font-mono text-[11px] text-purple-200">
                  intent: {lastAskResult.answer_response.intent}
                </span>
              </div>
              <p className="rounded-xl border border-[#253247] bg-[#080f1e] p-3.5 text-xs leading-relaxed text-slate-100">
                {lastAskResult.answer_response.answer}
              </p>

              {lastAskResult.answer_response.conflict_notes?.length > 0 && (
                <div className="rounded-xl border border-amber-500/35 bg-amber-500/10 p-3 text-xs text-amber-200">
                  <p className="font-semibold">Detected Conflict Disclosure:</p>
                  <ul className="mt-1 list-disc pl-4">
                    {lastAskResult.answer_response.conflict_notes.map((n, i) => (
                      <li key={i}>{n}</li>
                    ))}
                  </ul>
                </div>
              )}

              {lastAskResult.answer_response.selected_memories?.length > 0 && (
                <div className="space-y-2">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Cited Supporting Evidence ({lastAskResult.answer_response.selected_memories.length})
                  </p>
                  <div className="grid grid-cols-1 gap-2">
                    {lastAskResult.answer_response.selected_memories.map((ev) => (
                      <EvidenceCard key={ev.memory_id} item={ev} />
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Reactive Inspection Tabs */}
          <div className="rounded-2xl border border-[#253247] bg-[#111d30] p-4 space-y-4">
            <div className="flex flex-wrap gap-1.5 border-b border-[#253247] pb-3">
              {[
                { id: 'graph', label: `Live Graph (${flowData.nodes.length} nodes)` },
                {
                  id: 'timeline',
                  label: `Timeline (${session?.timeline?.entries?.length || 0})`,
                },
                {
                  id: 'decisions',
                  label: `Decisions (${session?.decisions?.length || 0}) & Conflicts (${session?.conflicts?.length || 0})`,
                },
                { id: 'trace', label: `Run Log (${session?.step_history?.length || 0})` },
              ].map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setActiveTab(t.id)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                    activeTab === t.id
                      ? 'border border-cyan-500/40 bg-cyan-500/15 text-cyan-200'
                      : 'text-slate-400 hover:bg-[#172438] hover:text-white'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>

            {activeTab === 'graph' && (
              <div className="space-y-3">
                <GraphLegend />
                <div className="h-[420px] w-full overflow-hidden rounded-xl border border-[#253247] bg-[#080f1e]">
                  {flowData.nodes.length === 0 ? (
                    <div className="flex h-full items-center justify-center text-xs text-slate-400">
                      Run Step 1 on the left to watch entities, memories, and decisions appear live.
                    </div>
                  ) : (
                    <ReactFlow nodes={flowData.nodes} edges={flowData.edges} fitView>
                      <Background color="#1e2d45" gap={18} />
                      <Controls />
                      <MiniMap
                        style={{ background: '#0d1628' }}
                        nodeColor="#22d3ee"
                        maskColor="rgba(8, 15, 30, 0.7)"
                      />
                    </ReactFlow>
                  )}
                </div>
              </div>
            )}

            {activeTab === 'timeline' && (
              <div className="max-h-[460px] overflow-y-auto pr-1">
                {!session?.timeline?.entries?.length ? (
                  <p className="py-10 text-center text-xs text-slate-400">
                    No timeline entries yet in this demo session.
                  </p>
                ) : (
                  session.timeline.entries.map((entry, idx) => (
                    <TimelineEvent
                      key={entry.memory.memory_id}
                      memory={entry.memory}
                      isLast={idx === session.timeline.entries.length - 1}
                    />
                  ))
                )}
              </div>
            )}

            {activeTab === 'decisions' && (
              <div className="space-y-4 max-h-[460px] overflow-y-auto pr-1 text-xs">
                {session?.conflicts?.length > 0 && (
                  <div className="space-y-2">
                    <p className="font-semibold text-amber-300">
                      Open Conflicts ({session.conflicts.length})
                    </p>
                    {session.conflicts.map((cf) => (
                      <div
                        key={cf.conflict_id}
                        className="rounded-xl border border-amber-500/35 bg-amber-500/10 p-3 space-y-1"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-mono text-amber-200">{cf.conflict_id}</span>
                          <span className="rounded bg-[#080f1e] px-2 py-0.5 text-[10px] uppercase text-amber-300">
                            {cf.status} · {cf.conflict_type}
                          </span>
                        </div>
                        <p className="text-slate-200">{cf.reason}</p>
                      </div>
                    ))}
                  </div>
                )}

                <div className="space-y-2">
                  <p className="font-semibold text-slate-200">
                    Phase 4 Decisions ({session?.decisions?.length || 0})
                  </p>
                  {(session?.decisions || []).length === 0 ? (
                    <p className="text-slate-400">No decisions executed yet.</p>
                  ) : (
                    session.decisions.map((dec) => (
                      <div
                        key={dec.decision_id}
                        className="rounded-xl border border-[#253247] bg-[#080f1e]/80 p-3 space-y-1.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <DecisionBadge action={dec.selected_action || dec.recommended_action} size="sm" />
                            <span className="font-mono text-[11px] text-slate-400">
                              {dec.conflict_type}
                            </span>
                          </div>
                          <span className="font-mono text-[11px] text-slate-400">
                            score {dec.confidence?.confidence_score?.toFixed(2) ?? '—'}
                          </span>
                        </div>
                        <p className="text-slate-300">{dec.explanation}</p>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}

            {activeTab === 'trace' && (
              <div className="space-y-2 max-h-[460px] overflow-y-auto pr-1 text-xs">
                {(session?.step_history || []).length === 0 ? (
                  <p className="py-10 text-center text-slate-400">
                    Execute any guided step or custom input to view live execution trace events.
                  </p>
                ) : (
                  [...session.step_history].reverse().map((ev) => (
                    <div
                      key={ev.action_id}
                      className="rounded-xl border border-[#253247] bg-[#080f1e]/80 p-3"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono text-[11px] text-cyan-300">
                          {ev.step_number ? `Step ${ev.step_number}` : 'Custom'} · {ev.action_kind}
                        </span>
                        <span className="font-mono text-[10px] text-slate-500">
                          {formatDateTime(ev.timestamp)}
                        </span>
                      </div>
                      <p className="mt-1 text-slate-200">{ev.input_text}</p>
                      <p className="mt-1 text-[11px] text-emerald-300">
                        Actual Outcome: {ev.actual_outcome}
                      </p>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      <ConfirmationDialog
        open={resetOpen}
        title="Reset Isolated Demo Session?"
        description="This will clear only your temporary Live Demo Lab sandbox memories, conflicts, and trace log back to 0 memories. Your real Neo4j graph and primary ChromaDB data remain completely untouched."
        confirmLabel="Reset Demo Sandbox"
        loading={resetting}
        onConfirm={handleReset}
        onCancel={() => setResetOpen(false)}
      />
    </div>
  );
}
