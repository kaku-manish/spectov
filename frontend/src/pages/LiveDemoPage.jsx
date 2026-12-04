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
    const isEntity = node.node_type === 'Entity';
    const isConflict = node.node_type === 'Conflict' || node.status === 'disputed';
    const isDecision = node.node_type === 'MemoryDecision';
    const isCurrent = node.status === 'current';

    const bg = isEntity
      ? '#202420'
      : isConflict
      ? '#FDF0EC'
      : isDecision
      ? '#EEF0FF'
      : isCurrent
      ? '#F4FBE0'
      : '#FFFFFF';
    const color = isEntity ? '#F7F7F2' : '#202420';
    const borderColor = isConflict
      ? '#E76F51'
      : isDecision || node.status === 'historical'
      ? '#625BF6'
      : isCurrent || isEntity
      ? '#202420'
      : '#717871';

    return {
      id: node.id,
      position: { x: 40 + col * 240, y: 30 + row * 120 },
      data: {
        label: `${node.node_type}: ${node.label}`,
      },
      style: {
        background: bg,
        color,
        border: `1.5px solid ${borderColor}`,
        borderRadius: 10,
        fontSize: 11,
        fontWeight: 600,
        fontFamily: 'JetBrains Mono',
        padding: '8px 10px',
        width: 215,
        boxShadow: '2px 2px 0px rgba(32, 36, 32, 0.14)',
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
            ? '#E76F51'
            : e.relationship_type === 'SUPERSEDES'
            ? '#625BF6'
            : e.relationship_type === 'DEPENDS_ON'
            ? '#3F37C9'
            : '#5C635C',
        strokeWidth: 1.8,
      },
      labelStyle: { fill: '#202420', fontSize: 10, fontWeight: 700 },
      labelBgStyle: { fill: '#FFFFFF', fillOpacity: 0.9 },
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
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#202420] bg-[#D5F24B] px-3 py-1 font-mono text-xs font-bold text-[#202420]">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            Isolated Session: {session?.session_id}
          </span>
        }
        actions={
          <button
            type="button"
            onClick={() => setResetOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#E76F51] bg-[#E76F51]/12 px-4 py-2 text-xs font-bold text-[#9F361C] hover:bg-[#E76F51] hover:text-white"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Reset Demo Session</span>
          </button>
        }
      />

      <div className="atlas-card flex flex-wrap items-center justify-between gap-2 border-[#625BF6]/35 bg-[#EEF0FF] px-4 py-3 text-xs text-[#202420]">
        <span className="flex items-center gap-2">
          <FlaskConical className="h-4 w-4 shrink-0 text-[#625BF6]" aria-hidden="true" />
          <span>
            <strong>Isolation Guaranteed:</strong> This sandbox uses temporary in-memory graph state
            + an isolated ChromaDB namespace. Resetting clears ONLY this demo session — real Neo4j
            and primary ChromaDB memories remain completely untouched.
          </span>
        </span>
        <span className="rounded-md border border-[#202420]/20 bg-white px-2.5 py-0.5 font-mono text-[11px] font-bold text-[#625BF6]">
          Steps Completed: {completedStepNums.length} / {session?.guided_steps?.length || 8}
        </span>
      </div>

      {error && <ErrorState title="Demo action error" message={error} />}

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <div className="atlas-card p-3.5">
          <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">Memories</p>
          <p className="mt-1 font-heading text-xl font-bold text-[#202420]">
            {session?.counts?.total_memories ?? 0}
          </p>
        </div>
        <div className="atlas-card bg-[#F4FBE0] p-3.5">
          <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#202420]">Current Active</p>
          <p className="mt-1 font-heading text-xl font-bold text-[#202420]">
            {session?.counts?.current_memories ?? 0}
          </p>
        </div>
        <div className="atlas-card p-3.5">
          <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">Historical</p>
          <p className="mt-1 font-heading text-xl font-bold text-[#625BF6]">
            {session?.counts?.historical_memories ?? 0}
          </p>
        </div>
        <div className="atlas-card bg-[#FDF0EC] p-3.5">
          <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#9F361C]">Open Conflicts</p>
          <p className="mt-1 font-heading text-xl font-bold text-[#E76F51]">
            {session?.counts?.open_conflicts ?? 0}
          </p>
        </div>
        <div className="atlas-card p-3.5">
          <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">Decisions</p>
          <p className="mt-1 font-heading text-xl font-bold text-[#625BF6]">
            {session?.counts?.total_decisions ?? 0}
          </p>
        </div>
        <div className="atlas-card p-3.5">
          <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">Sources</p>
          <p className="mt-1 font-heading text-xl font-bold text-[#202420]">
            {session?.sources?.length ?? 0}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className="space-y-4 xl:col-span-5">
          {pendingAnalyze?.preview && (
            <div className="atlas-card-tactile space-y-3 border-[#625BF6] bg-white p-4">
              <div className="flex items-center justify-between">
                <h3 className="font-mono text-xs font-bold uppercase tracking-wider text-[#625BF6]">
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
                  className="space-y-1 rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3 text-xs"
                >
                  <p className="font-heading font-bold text-[#202420]">
                    {f.entity} · <span className="text-[#625BF6]">{f.property}</span> ={' '}
                    <span className="font-mono">{f.value}</span>
                  </p>
                  <p className="font-mono text-[11px] text-[#5C635C]">
                    Context: {JSON.stringify(f.context || {})} · Effective: {f.valid_from || 'Now'}
                  </p>
                </div>
              ))}

              {pendingAnalyze.preview.decisions?.[0] && (
                <div className="space-y-2 rounded-xl border border-[#202420]/12 bg-[#EFEFE8] p-3 text-xs">
                  <p className="text-[#202420]">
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
                  className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-1.5 text-xs font-semibold text-[#202420] hover:bg-[#EFEFE8]"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={Boolean(busyStep)}
                  onClick={handleConfirmPending}
                  className="atlas-pill-lime inline-flex items-center gap-1.5 rounded-xl px-4 py-1.5 text-xs font-bold disabled:opacity-50"
                >
                  <Play className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Confirm &amp; Apply</span>
                </button>
              </div>
            </div>
          )}

          <div className="atlas-card space-y-3 p-4">
            <h2 className="font-heading text-sm font-bold text-[#202420]">Guided 8-Step Walkthrough</h2>
            <p className="text-xs text-[#5C635C]">
              Each step invokes real extraction, reasoning, and retrieval services without hardcoded outcomes.
            </p>

            <div className="max-h-[540px] space-y-2.5 overflow-y-auto pr-1">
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
                        ? 'border-[#625BF6] bg-[#EEF0FF]'
                        : isDone
                        ? 'border-[#202420]/30 bg-[#F4FBE0]'
                        : 'border-[#202420]/15 bg-[#F7F7F2]'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-heading text-xs font-bold text-[#202420]">
                            {step.title}
                          </span>
                          {isDone && (
                            <CheckCircle2 className="h-3.5 w-3.5 text-[#202420]" aria-hidden="true" />
                          )}
                        </div>
                        <p className="mt-1 font-mono text-[11px] font-medium text-[#625BF6]">
                          “{step.statement_or_question}”
                        </p>
                      </div>
                      <span className="shrink-0 rounded-md border border-[#202420]/20 bg-white px-2 py-0.5 font-mono text-[10px] font-bold text-[#202420]">
                        {step.expected_label}
                      </span>
                    </div>

                    <p className="mt-1.5 text-[11px] text-[#4C524C]">{step.explanation}</p>

                    <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
                      <span className="text-[10px] font-medium text-[#5C635C]">
                        {step.recommended_source_label || 'Hybrid Query Engine'}
                      </span>

                      {step.step_type === 'ingest' ? (
                        <button
                          type="button"
                          disabled={Boolean(busyStep)}
                          onClick={() => handleAnalyzeStep(step)}
                          className="inline-flex items-center gap-1 rounded-lg border border-[#202420] bg-[#D5F24B] px-3 py-1 text-[11px] font-bold text-[#202420] hover:bg-[#C8E933] disabled:opacity-50"
                        >
                          <Sparkles className="h-3 w-3" aria-hidden="true" />
                          <span>{isBusy ? 'Analyzing...' : 'Analyze Step'}</span>
                        </button>
                      ) : (
                        <button
                          type="button"
                          disabled={Boolean(busyStep)}
                          onClick={() => handleAskStep(step)}
                          className="inline-flex items-center gap-1 rounded-lg border border-[#202420] bg-[#625BF6] px-3 py-1 text-[11px] font-bold text-white hover:bg-[#524BE5] disabled:opacity-50"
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

          <form
            onSubmit={handleCustomSubmit}
            className="atlas-card space-y-3 p-4"
          >
            <div className="flex items-center justify-between">
              <h3 className="font-heading text-xs font-bold text-[#202420]">Custom Sandbox Input</h3>
              <div className="flex rounded-xl border border-[#202420]/15 bg-[#EFEFE8] p-0.5 text-[11px] font-semibold">
                <button
                  type="button"
                  onClick={() => setCustomMode('ingest')}
                  className={`rounded-lg px-2.5 py-1 ${
                    customMode === 'ingest'
                      ? 'bg-[#D5F24B] text-[#202420] shadow-xs'
                      : 'text-[#5C635C]'
                  }`}
                >
                  Add Fact
                </button>
                <button
                  type="button"
                  onClick={() => setCustomMode('ask')}
                  className={`rounded-lg px-2.5 py-1 ${
                    customMode === 'ask'
                      ? 'bg-[#625BF6] text-white shadow-xs'
                      : 'text-[#5C635C]'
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
                className="w-full rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-2 text-xs text-[#202420]"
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
                className="flex-1 rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-2 text-xs text-[#202420] placeholder:text-[#6C726B] focus:border-[#625BF6] focus:bg-white focus:outline-none"
              />
              <button
                type="submit"
                disabled={Boolean(busyStep) || !customInput.trim()}
                className="atlas-pill-lime rounded-xl px-4 py-2 text-xs font-bold disabled:opacity-50"
              >
                Run
              </button>
            </div>
          </form>
        </div>

        <div className="space-y-4 xl:col-span-7">
          {lastAskResult?.answer_response && (
            <div className="atlas-card-tactile space-y-3 border-[#625BF6] bg-white p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-heading text-sm font-bold text-[#202420]">
                  Grounded Answer Output ({lastAskResult.answer_response.answer_mode})
                </h2>
                <span className="rounded-md border border-[#625BF6]/30 bg-[#EEF0FF] px-2.5 py-0.5 font-mono text-[11px] font-semibold text-[#3F37C9]">
                  intent: {lastAskResult.answer_response.intent}
                </span>
              </div>
              <p className="rounded-xl border border-[#202420]/15 bg-[#F7F7F2] p-3.5 text-xs leading-relaxed text-[#202420]">
                {lastAskResult.answer_response.answer}
              </p>

              {lastAskResult.answer_response.conflict_notes?.length > 0 && (
                <div className="rounded-xl border border-[#E76F51]/45 bg-[#FDF0EC] p-3 text-xs text-[#8C2D15]">
                  <p className="font-bold">Detected Conflict Disclosure:</p>
                  <ul className="mt-1 list-disc pl-4">
                    {lastAskResult.answer_response.conflict_notes.map((n, i) => (
                      <li key={i}>{n}</li>
                    ))}
                  </ul>
                </div>
              )}

              {lastAskResult.answer_response.selected_memories?.length > 0 && (
                <div className="space-y-2">
                  <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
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

          <div className="atlas-card space-y-4 p-4">
            <div className="flex flex-wrap gap-1.5 border-b border-[#202420]/12 pb-3">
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
                  className={`rounded-xl px-3 py-1.5 text-xs font-bold transition-colors ${
                    activeTab === t.id
                      ? 'border border-[#202420] bg-[#D5F24B] text-[#202420]'
                      : 'border border-transparent text-[#5C635C] hover:bg-[#EFEFE8] hover:text-[#202420]'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>

            {activeTab === 'graph' && (
              <div className="space-y-3">
                <GraphLegend />
                <div className="h-[420px] w-full overflow-hidden rounded-xl border border-[#202420]/20 bg-[#FFFFFF]">
                  {flowData.nodes.length === 0 ? (
                    <div className="flex h-full items-center justify-center text-xs font-medium text-[#5C635C]">
                      Run Step 1 on the left to watch entities, memories, and decisions appear live.
                    </div>
                  ) : (
                    <ReactFlow nodes={flowData.nodes} edges={flowData.edges} fitView>
                      <Background color="rgba(32, 36, 32, 0.16)" gap={18} />
                      <Controls />
                      <MiniMap
                        style={{ background: '#EFEFE8', border: '1px solid #202420' }}
                        nodeColor="#625BF6"
                        maskColor="rgba(247, 247, 242, 0.72)"
                      />
                    </ReactFlow>
                  )}
                </div>
              </div>
            )}

            {activeTab === 'timeline' && (
              <div className="max-h-[460px] overflow-y-auto pr-1">
                {!session?.timeline?.entries?.length ? (
                  <p className="py-10 text-center text-xs text-[#5C635C]">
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
              <div className="max-h-[460px] space-y-4 overflow-y-auto pr-1 text-xs">
                {session?.conflicts?.length > 0 && (
                  <div className="space-y-2">
                    <p className="font-heading font-bold text-[#9F361C]">
                      Open Conflicts ({session.conflicts.length})
                    </p>
                    {session.conflicts.map((cf) => (
                      <div
                        key={cf.conflict_id}
                        className="space-y-1 rounded-xl border border-[#E76F51]/45 bg-[#FDF0EC] p-3"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-mono font-bold text-[#9F361C]">{cf.conflict_id}</span>
                          <span className="rounded border border-[#E76F51]/40 bg-white px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-[#9F361C]">
                            {cf.status} · {cf.conflict_type}
                          </span>
                        </div>
                        <p className="text-[#202420]">{cf.reason}</p>
                      </div>
                    ))}
                  </div>
                )}

                <div className="space-y-2">
                  <p className="font-heading font-bold text-[#202420]">
                    Phase 4 Decisions ({session?.decisions?.length || 0})
                  </p>
                  {(session?.decisions || []).length === 0 ? (
                    <p className="text-[#5C635C]">No decisions executed yet.</p>
                  ) : (
                    session.decisions.map((dec) => (
                      <div
                        key={dec.decision_id}
                        className="space-y-1.5 rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <DecisionBadge action={dec.selected_action || dec.recommended_action} size="sm" />
                            <span className="font-mono text-[11px] font-medium text-[#4C524C]">
                              {dec.conflict_type}
                            </span>
                          </div>
                          <span className="font-mono text-[11px] font-semibold text-[#625BF6]">
                            score {dec.confidence?.confidence_score?.toFixed(2) ?? '—'}
                          </span>
                        </div>
                        <p className="text-[#3A3F3A]">{dec.explanation}</p>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}

            {activeTab === 'trace' && (
              <div className="max-h-[460px] space-y-2 overflow-y-auto pr-1 text-xs">
                {(session?.step_history || []).length === 0 ? (
                  <p className="py-10 text-center text-xs text-[#5C635C]">
                    Execute any guided step or custom input to view live execution trace events.
                  </p>
                ) : (
                  [...session.step_history].reverse().map((ev) => (
                    <div
                      key={ev.action_id}
                      className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono text-[11px] font-bold text-[#625BF6]">
                          {ev.step_number ? `Step ${ev.step_number}` : 'Custom'} · {ev.action_kind}
                        </span>
                        <span className="font-mono text-[10px] text-[#5C635C]">
                          {formatDateTime(ev.timestamp)}
                        </span>
                      </div>
                      <p className="mt-1 font-medium text-[#202420]">{ev.input_text}</p>
                      <p className="mt-1 font-mono text-[11px] text-[#15803D]">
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
