import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  HelpCircle,
  Loader2,
  Network,
  RotateCcw,
  Sparkles,
  Wrench,
} from 'lucide-react';
import ConfidenceBreakdown from '../components/ConfidenceBreakdown';
import DemoSummaryView from '../components/demo/DemoSummaryView';
import KnowledgeGraphCanvas from '../components/KnowledgeGraphCanvas';
import MemoryStatusBadge from '../components/MemoryStatusBadge';
import PageHeader from '../components/PageHeader';
import ConfirmationDialog from '../components/common/ConfirmationDialog';
import DecisionBadge from '../components/common/DecisionBadge';
import ErrorState from '../components/common/ErrorState';
import LoadingSkeleton from '../components/common/LoadingSkeleton';
import { useToast } from '../components/common/ToastContext';
import {
  analyzeDemoMemory,
  askDemoQuestion,
  confirmDemoMemory,
  createDemoSession,
  getDemoSession,
  getLatestEvaluation,
  resetDemoSession,
} from '../services/phase6Service';
import {
  formatContextSummary,
  formatDateTime,
  formatPropertyLabel,
} from '../utils/formatters';
import { formatErrorDetails } from '../utils/phase6Helpers';

const STORAGE_KEY = 'memorymesh_live_demo_session_id';
const RESULTS_STORAGE_PREFIX = 'memorymesh_live_demo_results_';

const SCENARIO_META = {
  1: {
    title: 'Add Initial Memory',
    summary: 'Demonstrates how new information is extracted and stored.',
  },
  2: {
    title: 'Detect Duplicate Information',
    summary: 'Demonstrates semantic duplicate detection and evidence merging.',
  },
  3: {
    title: 'Update Existing Knowledge',
    summary: 'Demonstrates temporal updates and historical memory preservation.',
  },
  4: {
    title: 'Handle Contradictory Information',
    summary: 'Demonstrates contradiction detection and source-aware reasoning.',
  },
  5: {
    title: 'Understand Different Contexts',
    summary: 'Demonstrates how production and development memories coexist.',
  },
  6: {
    title: 'Retrieve Current Knowledge',
    summary: 'Demonstrates authoritative current-memory retrieval.',
  },
  7: {
    title: 'Retrieve Historical Knowledge',
    summary: 'Demonstrates point-in-time historical retrieval.',
  },
  8: {
    title: 'Retrieve Context-Specific Knowledge',
    summary: 'Demonstrates context isolation across environments.',
  },
};

function formatFactLine(fact, fallbackContext = {}) {
  if (!fact) return '—';
  const ctx = formatContextSummary(fact.context || fallbackContext);
  const prop = formatPropertyLabel(fact.property);
  return `${fact.entity} · ${prop}: ${fact.value} (${ctx})`;
}

function buildFactConfirmPayload(fact, matchedDec, preview, stepSpec) {
  const validUntil = fact.valid_until || null;
  let validFrom =
    fact.valid_from ||
    (!validUntil && stepSpec?.effective_date ? stepSpec.effective_date : null);
  if (validFrom && validUntil && validUntil <= validFrom) {
    validFrom = null;
  }
  return {
    fact_id: fact.fact_id,
    entity_id: matchedDec?.incoming_memory?.entity_id || null,
    entity: fact.entity,
    entity_type: fact.entity_type || 'concept',
    property: fact.property,
    value: fact.value,
    previous_value: fact.previous_value || null,
    context: fact.context || stepSpec?.context || {},
    valid_from: validFrom,
    valid_until: validUntil,
    temporal_expression: fact.temporal_expression || null,
    temporal_precision: fact.temporal_precision || 'none',
    assertion_type: fact.assertion_type || 'affirmed',
    raw_text: fact.raw_text || preview.input_text,
    status: 'pending_review',
    apply_decision: true,
    decision_id: matchedDec?.decision_id || null,
    confirm_replace: false,
  };
}

export default function LiveDemoPage() {
  const { pushToast } = useToast();
  const [session, setSession] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [activeIndex, setActiveIndex] = useState(0);
  const [processingStage, setProcessingStage] = useState('');
  const [busy, setBusy] = useState(false);

  // Per-step execution details captured in this session (reconstructed from session snapshot on reload)
  const [stepResults, setStepResults] = useState({});
  const [pendingReplaceConfirm, setPendingReplaceConfirm] = useState(null);

  // Expandable secondary sections & post-demo summary view
  const [showSummaryView, setShowSummaryView] = useState(false);
  const [evaluationBaseline, setEvaluationBaseline] = useState(null);
  const didAutoPositionRef = useRef(false);
  const [showGraph, setShowGraph] = useState(false);
  const [showTechnical, setShowTechnical] = useState(false);
  const [showCustomSandbox, setShowCustomSandbox] = useState(false);
  const [resetOpen, setResetOpen] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [resetCounter, setResetCounter] = useState(0);

  // Custom Sandbox state
  const [customMode, setCustomMode] = useState('ingest');
  const [customInput, setCustomInput] = useState('');
  const [customSourceId, setCustomSourceId] = useState('DEMO-SRC-DEPLOY');
  const [customPreview, setCustomPreview] = useState(null);
  const [customConfirmReplace, setCustomConfirmReplace] = useState(false);
  const [customAskResult, setCustomAskResult] = useState(null);
  const [customOutcomeNote, setCustomOutcomeNote] = useState(null);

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
      const created = await createDemoSession('Interactive Live Demo');
      window.sessionStorage.setItem(STORAGE_KEY, created.session_id);
      setSession(created);
    } catch (err) {
      setError(formatErrorDetails(err, 'Unable to initialize the demo session.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    initSession();
    getLatestEvaluation()
      .then((res) => {
        if (res?.status === 'evaluated' && res?.phase7?.baseline_comparison) {
          setEvaluationBaseline(res.phase7.baseline_comparison);
        }
      })
      .catch(() => {});
  }, [initSession]);

  const guidedSteps = useMemo(() => session?.guided_steps || [], [session?.guided_steps]);

  // Only consider step_history entries after the latest reset event (backend appends reset entries to step_history)
  const activeStepHistory = useMemo(() => {
    const history = session?.step_history || [];
    let lastResetIdx = -1;
    for (let i = history.length - 1; i >= 0; i -= 1) {
      if (history[i].action_kind === 'reset') {
        lastResetIdx = i;
        break;
      }
    }
    return lastResetIdx >= 0 ? history.slice(lastResetIdx + 1) : history;
  }, [session?.step_history]);

  // Derive completed steps directly from active session history (prevents 0/8 mismatch on navigation/reload)
  const completedStepNums = useMemo(() => {
    const done = new Set();
    for (const ev of activeStepHistory) {
      if (ev.step_number && (ev.action_kind === 'confirm' || ev.action_kind === 'query')) {
        done.add(ev.step_number);
      }
    }
    return Array.from(done).sort((a, b) => a - b);
  }, [activeStepHistory]);

  const allScenariosCompleted = useMemo(
    () =>
      guidedSteps.length > 0 &&
      guidedSteps.every((step) => completedStepNums.includes(step.step_number)),
    [guidedSteps, completedStepNums]
  );

  // Persist per-step full answers/decisions per isolated session so navigating tabs preserves summary citations
  useEffect(() => {
    const sid = session?.session_id;
    if (!sid || completedStepNums.length === 0) return;
    if (Object.keys(stepResults).length > 0) {
      try {
        window.sessionStorage.setItem(
          `${RESULTS_STORAGE_PREFIX}${sid}`,
          JSON.stringify(stepResults)
        );
      } catch {
        // Ignore storage quota issues
      }
    }
  }, [session?.session_id, completedStepNums.length, stepResults]);

  useEffect(() => {
    const sid = session?.session_id;
    if (!sid || completedStepNums.length === 0 || Object.keys(stepResults).length > 0) return;
    try {
      const saved = window.sessionStorage.getItem(`${RESULTS_STORAGE_PREFIX}${sid}`);
      if (saved) {
        const parsed = JSON.parse(saved);
        if (parsed && typeof parsed === 'object') {
          setStepResults(parsed);
        }
      }
    } catch {
      // Ignore parse failure
    }
  }, [session?.session_id, completedStepNums.length, stepResults]);

  // Never keep summary open if active demo session is reset or incomplete
  useEffect(() => {
    if (!allScenariosCompleted && showSummaryView) {
      setShowSummaryView(false);
    }
  }, [allScenariosCompleted, showSummaryView]);

  // Jump to next uncompleted step (or Step 8 if all 8 finished) once when returning mid/post-demo
  useEffect(() => {
    if (!guidedSteps.length || didAutoPositionRef.current) return;
    didAutoPositionRef.current = true;
    if (completedStepNums.length > 0) {
      const nextUnfinished = guidedSteps.findIndex(
        (s) => !completedStepNums.includes(s.step_number)
      );
      setActiveIndex(nextUnfinished !== -1 ? nextUnfinished : guidedSteps.length - 1);
    }
  }, [guidedSteps, completedStepNums]);

  const activeStep = guidedSteps[activeIndex] || null;
  const activeMeta = activeStep ? SCENARIO_META[activeStep.step_number] || {} : {};

  const refreshSession = useCallback(async (sid) => {
    const snap = await getDemoSession(sid);
    setSession(snap);
    return snap;
  }, []);

  const handleRunIngestStep = async (step) => {
    if (!session || busy) return;
    setBusy(true);
    setError(null);
    setPendingReplaceConfirm(null);

    try {
      setProcessingStage('Understanding new information...');
      const analyzeRes = await analyzeDemoMemory(session.session_id, {
        text: step.statement_or_question,
        source_id: step.recommended_source_id || 'DEMO-SRC-DEPLOY',
        effective_date: step.effective_date || null,
        context: step.context || {},
        step_number: step.step_number,
        expected_action: step.expected_label,
      });

      const preview = analyzeRes.preview;
      const firstDecision = preview?.decisions?.[0] || null;
      const recommendedAction = firstDecision?.recommended_action || null;

      // Preserve explicit confirmation guard if the engine ever returns REPLACE
      if (recommendedAction === 'REPLACE') {
        setPendingReplaceConfirm({ analyzeRes, step });
        await refreshSession(session.session_id);
        setBusy(false);
        setProcessingStage('');
        return;
      }

      setProcessingStage('Evaluating decision and updating demo memory...');
      const facts = (preview?.extracted_facts || []).map((f, idx) =>
        buildFactConfirmPayload(f, preview?.decisions?.[idx], preview, step)
      );

      if (facts.length === 0) {
        await refreshSession(session.session_id);
        setStepResults((prev) => ({
          ...prev,
          [step.step_number]: {
            kind: 'ingest',
            analyzeRes,
            confirmRes: null,
          },
        }));
        return;
      }

      const confirmRes = await confirmDemoMemory(session.session_id, {
        analysis_id: preview.analysis_id,
        idempotency_key: `demo-step-${step.step_number}-${preview.analysis_id}`,
        source_id: preview.source_id,
        facts,
        relationships: preview.extracted_relationships || [],
        step_number: step.step_number,
        expected_action: step.expected_label,
      });

      await refreshSession(session.session_id);

      setStepResults((prev) => ({
        ...prev,
        [step.step_number]: {
          kind: 'ingest',
          analyzeRes,
          confirmRes,
        },
      }));
    } catch (err) {
      const msg = formatErrorDetails(err, 'Unable to process scenario.');
      setError(msg);
      pushToast({ title: 'Demo step failed', description: msg, tone: 'error' });
    } finally {
      setBusy(false);
      setProcessingStage('');
    }
  };

  const handleConfirmPendingReplace = async () => {
    if (!session || !pendingReplaceConfirm || busy) return;
    const { analyzeRes, step } = pendingReplaceConfirm;
    const preview = analyzeRes.preview;
    setBusy(true);
    setProcessingStage('Applying confirmed replacement...');
    try {
      const facts = (preview.extracted_facts || []).map((f, idx) => ({
        ...buildFactConfirmPayload(f, preview.decisions?.[idx], preview, step),
        confirm_replace: true,
      }));
      const confirmRes = await confirmDemoMemory(session.session_id, {
        analysis_id: preview.analysis_id,
        idempotency_key: `demo-replace-${preview.analysis_id}`,
        source_id: preview.source_id,
        facts,
        relationships: preview.extracted_relationships || [],
        step_number: step.step_number,
        expected_action: step.expected_label,
      });
      setPendingReplaceConfirm(null);
      await refreshSession(session.session_id);
      setStepResults((prev) => ({
        ...prev,
        [step.step_number]: { kind: 'ingest', analyzeRes, confirmRes },
      }));
    } catch (err) {
      setError(formatErrorDetails(err, 'Replacement confirmation failed.'));
    } finally {
      setBusy(false);
      setProcessingStage('');
    }
  };

  const handleRunAskStep = async (step) => {
    if (!session || busy) return;
    setBusy(true);
    setError(null);
    setProcessingStage('Retrieving supporting evidence...');
    try {
      const askRes = await askDemoQuestion(session.session_id, {
        question: step.statement_or_question,
        context_override: Object.keys(step.context || {}).length > 0 ? step.context : null,
        step_number: step.step_number,
        expected_answer: step.expected_label,
      });
      await refreshSession(session.session_id);
      setStepResults((prev) => ({
        ...prev,
        [step.step_number]: {
          kind: 'query',
          askRes,
        },
      }));
    } catch (err) {
      const msg = formatErrorDetails(err, 'Unable to retrieve an answer.');
      setError(msg);
      pushToast({ title: 'Query failed', description: msg, tone: 'error' });
    } finally {
      setBusy(false);
      setProcessingStage('');
    }
  };

  const handleReset = async () => {
    if (!session) return;
    setResetting(true);
    setError(null);
    try {
      const fresh = await resetDemoSession(session.session_id);
      try {
        window.sessionStorage.removeItem(`${RESULTS_STORAGE_PREFIX}${session.session_id}`);
      } catch {
        // Ignore storage errors
      }
      setSession(fresh);
      setStepResults({});
      setShowSummaryView(false);
      didAutoPositionRef.current = false;
      setPendingReplaceConfirm(null);
      setCustomPreview(null);
      setCustomAskResult(null);
      setCustomOutcomeNote(null);
      setCustomInput('');
      setActiveIndex(0);
      setResetCounter((c) => c + 1);
      setResetOpen(false);
      pushToast({
        title: 'Demo reset',
        description: 'Isolated demo sandbox cleared cleanly.',
        tone: 'info',
      });
    } catch (err) {
      setError(formatErrorDetails(err, 'Failed to reset demo session.'));
    } finally {
      setResetting(false);
    }
  };

  // Custom sandbox handlers
  const handleCustomAnalyzeOrAsk = async (e) => {
    e.preventDefault();
    if (!customInput.trim() || !session || busy) return;
    setBusy(true);
    setError(null);
    setCustomOutcomeNote(null);

    try {
      if (customMode === 'ingest') {
        setProcessingStage('Analyzing custom statement...');
        setCustomPreview(null);
        setCustomConfirmReplace(false);
        const res = await analyzeDemoMemory(session.session_id, {
          text: customInput.trim(),
          source_id: customSourceId,
        });
        setCustomPreview(res);
        await refreshSession(session.session_id);
      } else {
        setProcessingStage('Retrieving answer from demo memories...');
        const res = await askDemoQuestion(session.session_id, {
          question: customInput.trim(),
        });
        setCustomAskResult(res);
        await refreshSession(session.session_id);
      }
    } catch (err) {
      setError(formatErrorDetails(err, 'Custom sandbox execution failed.'));
    } finally {
      setBusy(false);
      setProcessingStage('');
    }
  };

  const handleConfirmCustom = async () => {
    if (!session || !customPreview?.preview || busy) return;
    const preview = customPreview.preview;
    const recAction = preview.decisions?.[0]?.recommended_action;
    if (recAction === 'REPLACE' && !customConfirmReplace) {
      setError('Please check the replacement confirmation box before applying REPLACE.');
      return;
    }
    setBusy(true);
    setProcessingStage('Applying custom decision...');
    try {
      const facts = (preview.extracted_facts || []).map((f, idx) => ({
        ...buildFactConfirmPayload(f, preview.decisions?.[idx], preview, null),
        confirm_replace: Boolean(customConfirmReplace),
      }));
      const res = await confirmDemoMemory(session.session_id, {
        analysis_id: preview.analysis_id,
        idempotency_key: `demo-custom-${preview.analysis_id}`,
        source_id: preview.source_id,
        facts,
        relationships: preview.extracted_relationships || [],
      });
      setCustomPreview(null);
      setCustomConfirmReplace(false);
      setCustomOutcomeNote(
        `Applied ${res.actual_actions.join(', ')} for "${customInput.trim()}".`
      );
      setCustomInput('');
      await refreshSession(session.session_id);
    } catch (err) {
      setError(formatErrorDetails(err, 'Failed to apply custom memory.'));
    } finally {
      setBusy(false);
      setProcessingStage('');
    }
  };

  // Reconstruct display data for the active step (from stepResults or active session history after last reset)
  const activeResult = useMemo(() => {
    if (!activeStep) return null;
    if (stepResults[activeStep.step_number]) {
      return stepResults[activeStep.step_number];
    }
    const histEntries = activeStepHistory.filter(
      (ev) => ev.step_number === activeStep.step_number
    );
    if (histEntries.length === 0) return null;
    const confirmEv = [...histEntries].reverse().find((ev) => ev.action_kind === 'confirm');
    const queryEv = [...histEntries].reverse().find((ev) => ev.action_kind === 'query');

    if (activeStep.step_type === 'ingest' && confirmEv) {
      const matchedDecision = (session?.decisions || []).find((d) =>
        (d.incoming_memory?.raw_text || '')
          .toLowerCase()
          .includes(activeStep.statement_or_question.slice(0, 24).toLowerCase())
      );
      return {
        kind: 'reconstructed_ingest',
        action: confirmEv.actual_outcome,
        decision: matchedDecision || null,
        matchedExpected: confirmEv.matched_expected,
      };
    }
    if (activeStep.step_type === 'query' && queryEv) {
      return {
        kind: 'reconstructed_query',
        answerText: queryEv.actual_outcome,
        matchedExpected: queryEv.matched_expected,
      };
    }
    return null;
  }, [activeStep, stepResults, activeStepHistory, session?.decisions]);

  const isStepCompleted = activeStep
    ? completedStepNums.includes(activeStep.step_number)
    : false;

  if (loading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Live Demo" />
        <LoadingSkeleton variant="cards" rows={4} />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <PageHeader
        title="Live Demo"
        subtitle="How MemoryMesh Works — Step through 8 interactive scenarios in a private sandbox without modifying stored data."
        actions={
          <button
            type="button"
            onClick={() => setResetOpen(true)}
            disabled={resetting || busy}
            className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold text-[#9F361C] hover:border-[#E76F51]/50 hover:bg-orange-50 disabled:opacity-50"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            Reset Demo
          </button>
        }
      />

      {error && <ErrorState title="Demo issue" message={error} />}

      {showSummaryView && allScenariosCompleted ? (
        <DemoSummaryView
          session={session}
          guidedSteps={guidedSteps}
          completedStepNums={completedStepNums}
          activeStepHistory={activeStepHistory}
          stepResults={stepResults}
          evaluationBaseline={evaluationBaseline}
          resetCounter={resetCounter}
          busy={busy || resetting}
          onBackToScenarios={() => setShowSummaryView(false)}
          onRestartDemo={() => setResetOpen(true)}
        />
      ) : (
        <>
          {/* Step Progress Stepper */}
      <section className="mm-card p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <span className="text-xs font-semibold text-[#1C201C]">
              Scenario {activeIndex + 1} of {guidedSteps.length || 8}
            </span>
            <span className="rounded-full bg-[#625BF6]/10 px-2.5 py-0.5 text-xs font-medium text-[#625BF6]">
              Progress: {completedStepNums.length} / {guidedSteps.length || 8} completed
            </span>
          </div>
          <span className="text-xs text-[#6B726B]">
            Sandbox Memories: <strong className="text-[#1C201C]">{session?.counts?.total_memories ?? 0}</strong>
            {' · '}
            Conflicts: <strong className="text-[#1C201C]">{session?.counts?.open_conflicts ?? 0}</strong>
          </span>
        </div>

        {/* Visual Progress Bar + Stepper Pills */}
        <div className="grid grid-cols-4 gap-1.5 sm:grid-cols-8">
          {guidedSteps.map((step, idx) => {
            const done = completedStepNums.includes(step.step_number);
            const active = idx === activeIndex;
            const meta = SCENARIO_META[step.step_number] || {};
            return (
              <button
                key={step.step_number}
                type="button"
                onClick={() => setActiveIndex(idx)}
                title={meta.title || step.title}
                className={`flex items-center justify-center gap-1.5 rounded-lg border px-2 py-1.5 text-xs font-medium transition ${
                  active
                    ? 'border-[#625BF6] bg-[#625BF6] text-white shadow-xs'
                    : done
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100'
                    : 'border-[#1C201C]/12 bg-[#F8F8F5] text-[#4B524B] hover:bg-[#F2F2ED]'
                }`}
              >
                {done && !active ? (
                  <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600" aria-hidden="true" />
                ) : (
                  <span className="font-mono text-[11px] font-bold">{step.step_number}</span>
                )}
                <span className="hidden truncate md:inline">Step {step.step_number}</span>
              </button>
            );
          })}
        </div>
      </section>

      {/* Main Two-Column Active Scenario Wizard */}
      {activeStep && (
        <section className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          {/* LEFT PANEL: Scenario Input & Action */}
          <div className="mm-card-elevated flex flex-col justify-between p-6 lg:col-span-5">
            <div className="space-y-4">
              <div className="flex items-center justify-between gap-2">
                <span className="rounded-full bg-[#625BF6]/10 px-3 py-1 text-xs font-semibold text-[#625BF6]">
                  Step {activeStep.step_number} of {guidedSteps.length}
                </span>
                {isStepCompleted && (
                  <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-800">
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Completed
                  </span>
                )}
              </div>

              <div>
                <h2 className="font-heading text-xl font-bold text-[#1C201C]">
                  {activeMeta.title || activeStep.title}
                </h2>
                <p className="mt-1 text-sm text-[#4B524B]">
                  {activeMeta.summary || activeStep.explanation}
                </p>
              </div>

              <div className="space-y-3 rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-4">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
                    {activeStep.step_type === 'ingest' ? 'Incoming Information' : 'Question'}
                  </p>
                  <p className="mt-1 text-sm font-medium leading-relaxed text-[#1C201C]">
                    “{activeStep.statement_or_question}”
                  </p>
                </div>

                {activeStep.recommended_source_label && (
                  <div className="border-t border-[#1C201C]/10 pt-2.5">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
                      Information Source
                    </p>
                    <p className="mt-0.5 text-xs font-medium text-[#1C201C]">
                      {activeStep.recommended_source_label}
                    </p>
                  </div>
                )}

                {(Object.keys(activeStep.context || {}).length > 0 ||
                  activeStep.effective_date) && (
                  <div className="flex flex-wrap gap-2 border-t border-[#1C201C]/10 pt-2.5 text-xs">
                    {Object.keys(activeStep.context || {}).length > 0 && (
                      <span className="rounded-md border border-[#625BF6]/25 bg-white px-2 py-0.5 font-medium text-[#4338CA]">
                        Context: {formatContextSummary(activeStep.context)}
                      </span>
                    )}
                    {activeStep.effective_date && (
                      <span className="rounded-md border border-[#1C201C]/12 bg-white px-2 py-0.5 font-mono text-[11px] text-[#4B524B]">
                        Effective: {activeStep.effective_date}
                      </span>
                    )}
                  </div>
                )}
              </div>

              {pendingReplaceConfirm &&
                pendingReplaceConfirm.step.step_number === activeStep.step_number && (
                  <div className="space-y-2.5 rounded-xl border border-[#E76F51]/40 bg-orange-50 p-3.5 text-xs text-[#9F361C]">
                    <p className="font-semibold">
                      Explicit confirmation required before replacing an active memory.
                    </p>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={handleConfirmPendingReplace}
                      className="rounded-lg bg-[#E76F51] px-3.5 py-2 font-semibold text-white hover:bg-[#d65f42] disabled:opacity-50"
                    >
                      Confirm Replacement
                    </button>
                  </div>
                )}

              <div className="pt-1">
                {activeStep.step_type === 'ingest' ? (
                  <button
                    type="button"
                    disabled={busy || isStepCompleted}
                    onClick={() => handleRunIngestStep(activeStep)}
                    className="mm-btn-primary inline-flex w-full items-center justify-center gap-2 rounded-xl px-5 py-3 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-55"
                  >
                    {busy ? (
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    ) : (
                      <Sparkles className="h-4 w-4" aria-hidden="true" />
                    )}
                    <span>
                      {busy
                        ? processingStage || 'Analyzing...'
                        : isStepCompleted
                        ? 'Scenario Executed'
                        : 'Analyze Memory'}
                    </span>
                  </button>
                ) : (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleRunAskStep(activeStep)}
                    className="mm-btn-primary inline-flex w-full items-center justify-center gap-2 rounded-xl px-5 py-3 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-55"
                  >
                    {busy ? (
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    ) : (
                      <HelpCircle className="h-4 w-4" aria-hidden="true" />
                    )}
                    <span>
                      {busy
                        ? processingStage || 'Retrieving...'
                        : isStepCompleted
                        ? 'Ask Again'
                        : 'Ask'}
                    </span>
                  </button>
                )}
              </div>
            </div>

            {/* Previous / Next Controls */}
            <div className="mt-6 flex items-center justify-between border-t border-[#1C201C]/10 pt-4">
              <button
                type="button"
                disabled={activeIndex === 0 || busy}
                onClick={() => setActiveIndex((i) => Math.max(0, i - 1))}
                className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold disabled:cursor-not-allowed disabled:opacity-45"
              >
                <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                Previous
              </button>

              {activeIndex >= guidedSteps.length - 1 && allScenariosCompleted ? (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => setShowSummaryView(true)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#D5F24B] px-4 py-2 text-xs font-semibold text-[#1C201C] ring-1 ring-[#1C201C]/20 transition hover:bg-[#cbe83d] disabled:cursor-not-allowed disabled:opacity-45"
                >
                  View Demo Summary
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              ) : (
                <button
                  type="button"
                  disabled={activeIndex >= guidedSteps.length - 1 || busy}
                  onClick={() => setActiveIndex((i) => Math.min(guidedSteps.length - 1, i + 1))}
                  className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold transition disabled:cursor-not-allowed disabled:opacity-45 ${
                    isStepCompleted && activeIndex < guidedSteps.length - 1
                      ? 'bg-[#D5F24B] text-[#1C201C] ring-1 ring-[#1C201C]/20 hover:bg-[#cbe83d]'
                      : 'mm-btn-secondary'
                  }`}
                >
                  Next
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              )}
            </div>
          </div>

          {/* RIGHT PANEL: Actual Result, Explanation & Updated Memory State */}
          <div className="mm-card flex flex-col justify-between p-6 lg:col-span-7">
            {busy ? (
              <div className="flex min-h-[320px] flex-col items-center justify-center rounded-xl bg-[#F8F8F5] p-8 text-center">
                <Loader2 className="h-8 w-8 animate-spin text-[#625BF6]" aria-hidden="true" />
                <p className="mt-3 font-heading text-base font-semibold text-[#1C201C]">
                  {processingStage || 'Processing...'}
                </p>
                <p className="mt-1 text-xs text-[#6B726B]">
                  Running extraction, semantic comparison, and reasoning in the demo sandbox.
                </p>
              </div>
            ) : !activeResult ? (
              <div className="flex min-h-[320px] flex-col items-center justify-center rounded-xl border border-dashed border-[#1C201C]/15 bg-[#F8F8F5] p-8 text-center">
                <Sparkles className="h-7 w-7 text-[#625BF6]/70" aria-hidden="true" />
                <h3 className="mt-3 font-heading text-base font-semibold text-[#1C201C]">
                  Ready to Run Scenario {activeStep.step_number}
                </h3>
                <p className="mt-1 max-w-md text-xs leading-relaxed text-[#4B524B]">
                  Click{' '}
                  <strong>
                    {activeStep.step_type === 'ingest' ? 'Analyze Memory' : 'Ask'}
                  </strong>{' '}
                  on the left to inspect the actual decision, reasoning explanation, and
                  updated memory state.
                </p>
                {activeStep.step_number > 1 && completedStepNums.length === 0 && (
                  <p className="mt-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs text-amber-800">
                    Tip: Run scenarios 1 through 8 in order to observe how MemoryMesh evolves knowledge step by step.
                  </p>
                )}
              </div>
            ) : activeStep.step_type === 'ingest' ? (
              <IngestResultView
                result={activeResult}
                step={activeStep}
                sessionMemories={session?.memories || []}
              />
            ) : (
              <QueryResultView result={activeResult} />
            )}
          </div>
        </section>
      )}

      {/* Collapsible Knowledge Graph */}
      <section className="mm-card overflow-hidden">
        <button
          type="button"
          onClick={() => setShowGraph((v) => !v)}
          aria-expanded={showGraph}
          className="flex w-full items-center justify-between px-5 py-3.5 text-left hover:bg-[#F8F8F5]"
        >
          <div className="flex items-center gap-2.5">
            <Network className="h-4 w-4 text-[#625BF6]" aria-hidden="true" />
            <span className="font-heading text-sm font-semibold text-[#1C201C]">
              View Knowledge Graph
            </span>
            <span className="rounded-full bg-[#F2F2ED] px-2 py-0.5 text-xs text-[#4B524B]">
              {session?.graph?.nodes?.length || 0} nodes · {session?.graph?.edges?.length || 0} relationships
            </span>
          </div>
          {showGraph ? (
            <ChevronUp className="h-4 w-4 text-[#6B726B]" />
          ) : (
            <ChevronDown className="h-4 w-4 text-[#6B726B]" />
          )}
        </button>

        {showGraph && (
          <div className="border-t border-[#1C201C]/10 p-5">
            <KnowledgeGraphCanvas
              graph={session?.graph}
              heightClass="h-[420px]"
              resetKey={`${session?.session_id}-${resetCounter}`}
              emptyMessage="Run Scenario 1 to see entities, memories, contexts, and decisions appear in the knowledge graph."
            />
          </div>
        )}
      </section>

      {/* Expandable Technical Details */}
      <section className="mm-card overflow-hidden">
        <button
          type="button"
          onClick={() => setShowTechnical((v) => !v)}
          aria-expanded={showTechnical}
          className="flex w-full items-center justify-between px-5 py-3.5 text-left hover:bg-[#F8F8F5]"
        >
          <div className="flex items-center gap-2.5">
            <Wrench className="h-4 w-4 text-[#625BF6]" aria-hidden="true" />
            <span className="font-heading text-sm font-semibold text-[#1C201C]">
              Technical Details
            </span>
            <span className="text-xs text-[#6B726B]">
              Reasoning scores, source metadata, and execution log
            </span>
          </div>
          {showTechnical ? (
            <ChevronUp className="h-4 w-4 text-[#6B726B]" />
          ) : (
            <ChevronDown className="h-4 w-4 text-[#6B726B]" />
          )}
        </button>

        {showTechnical && (
          <div className="space-y-5 border-t border-[#1C201C]/10 p-5 text-xs">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
              <div className="rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-3">
                <p className="text-[#6B726B]">Total Memories</p>
                <p className="mt-1 font-heading text-lg font-bold text-[#1C201C]">
                  {session?.counts?.total_memories ?? 0}
                </p>
              </div>
              <div className="rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-3">
                <p className="text-[#6B726B]">Current</p>
                <p className="mt-1 font-heading text-lg font-bold text-emerald-700">
                  {session?.counts?.current_memories ?? 0}
                </p>
              </div>
              <div className="rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-3">
                <p className="text-[#6B726B]">Historical</p>
                <p className="mt-1 font-heading text-lg font-bold text-slate-700">
                  {session?.counts?.historical_memories ?? 0}
                </p>
              </div>
              <div className="rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-3">
                <p className="text-[#6B726B]">Open Conflicts</p>
                <p className="mt-1 font-heading text-lg font-bold text-[#C84A2A]">
                  {session?.counts?.open_conflicts ?? 0}
                </p>
              </div>
              <div className="rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-3">
                <p className="text-[#6B726B]">Decisions</p>
                <p className="mt-1 font-heading text-lg font-bold text-[#625BF6]">
                  {session?.counts?.total_decisions ?? 0}
                </p>
              </div>
            </div>

            {activeResult?.analyzeRes?.preview?.decisions?.[0]?.confidence && (
              <ConfidenceBreakdown
                confidence={activeResult.analyzeRes.preview.decisions[0].confidence}
              />
            )}

            {session?.conflicts?.length > 0 && (
              <div className="space-y-2">
                <p className="font-heading font-semibold text-[#9F361C]">
                  Active Conflicts ({session.conflicts.length})
                </p>
                {session.conflicts.map((cf) => (
                  <div
                    key={cf.conflict_id}
                    className="rounded-xl border border-[#E76F51]/35 bg-orange-50 p-3"
                  >
                    <div className="flex items-center justify-between font-mono text-[11px]">
                      <span className="font-semibold text-[#9F361C]">{cf.conflict_id}</span>
                      <span>
                        {cf.status} · {cf.conflict_type}
                      </span>
                    </div>
                    <p className="mt-1 text-[#1C201C]">{cf.reason}</p>
                  </div>
                ))}
              </div>
            )}

            <div className="space-y-2">
              <p className="font-heading font-semibold text-[#1C201C]">
                Execution Log ({activeStepHistory.length})
              </p>
              {activeStepHistory.length === 0 ? (
                <p className="text-[#6B726B]">No actions executed in this session yet.</p>
              ) : (
                <div className="max-h-60 space-y-2 overflow-y-auto pr-1">
                  {[...activeStepHistory].reverse().map((ev) => (
                    <div
                      key={ev.action_id}
                      className="rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-3"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono text-[11px] font-semibold text-[#625BF6]">
                          {ev.step_number ? `Step ${ev.step_number}` : 'Custom'} · {ev.action_kind}
                          {ev.used_gemini ? ' · Gemini' : ''}
                        </span>
                        <span className="font-mono text-[10px] text-[#6B726B]">
                          {formatDateTime(ev.timestamp)}
                        </span>
                      </div>
                      <p className="mt-1 text-[#1C201C]">{ev.input_text}</p>
                      <p className="mt-0.5 font-mono text-[11px] text-emerald-700">
                        Outcome: {ev.actual_outcome}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </section>

      {/* Optional "Try Your Own Example" Sandbox */}
      <section className="mm-card overflow-hidden">
        <button
          type="button"
          onClick={() => setShowCustomSandbox((v) => !v)}
          aria-expanded={showCustomSandbox}
          className="flex w-full items-center justify-between px-5 py-3.5 text-left hover:bg-[#F8F8F5]"
        >
          <div className="flex items-center gap-2.5">
            <Sparkles className="h-4 w-4 text-[#625BF6]" aria-hidden="true" />
            <span className="font-heading text-sm font-semibold text-[#1C201C]">
              Try Your Own Example
            </span>
            <span className="text-xs text-[#6B726B]">
              Test custom statements or questions inside this demo sandbox
            </span>
          </div>
          {showCustomSandbox ? (
            <ChevronUp className="h-4 w-4 text-[#6B726B]" />
          ) : (
            <ChevronDown className="h-4 w-4 text-[#6B726B]" />
          )}
        </button>

        {showCustomSandbox && (
          <div className="space-y-4 border-t border-[#1C201C]/10 p-5">
            <form onSubmit={handleCustomAnalyzeOrAsk} className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="inline-flex rounded-xl border border-[#1C201C]/12 bg-[#F8F8F5] p-1 text-xs font-medium">
                  <button
                    type="button"
                    onClick={() => {
                      setCustomMode('ingest');
                      setCustomAskResult(null);
                    }}
                    className={`rounded-lg px-3 py-1 transition ${
                      customMode === 'ingest'
                        ? 'bg-[#625BF6] text-white'
                        : 'text-[#4B524B] hover:text-[#1C201C]'
                    }`}
                  >
                    Add Information
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setCustomMode('ask');
                      setCustomPreview(null);
                    }}
                    className={`rounded-lg px-3 py-1 transition ${
                      customMode === 'ask'
                        ? 'bg-[#625BF6] text-white'
                        : 'text-[#4B524B] hover:text-[#1C201C]'
                    }`}
                  >
                    Ask Question
                  </button>
                </div>

                {customMode === 'ingest' && (
                  <select
                    value={customSourceId}
                    onChange={(e) => setCustomSourceId(e.target.value)}
                    aria-label="Custom example source"
                    className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-1.5 text-xs text-[#1C201C]"
                  >
                    {(session?.sources || []).map((s) => (
                      <option key={s.source_id} value={s.source_id}>
                        {s.source_name} ({s.verified ? 'Verified' : 'Unverified'})
                      </option>
                    ))}
                  </select>
                )}
              </div>

              <div className="flex flex-col gap-2 sm:flex-row">
                <input
                  value={customInput}
                  onChange={(e) => setCustomInput(e.target.value)}
                  placeholder={
                    customMode === 'ingest'
                      ? 'e.g., Server Demo uses PostgreSQL 16 in production.'
                      : 'Ask any question about the demo memories...'
                  }
                  className="flex-1 rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3.5 py-2.5 text-xs text-[#1C201C] placeholder:text-[#6B726B] focus:border-[#625BF6] focus:bg-white focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={busy || !customInput.trim()}
                  className="mm-btn-primary rounded-xl px-5 py-2.5 text-xs font-semibold disabled:opacity-50"
                >
                  {customMode === 'ingest' ? 'Analyze' : 'Ask'}
                </button>
              </div>
            </form>

            {customPreview?.preview && (
              <div className="space-y-3 rounded-xl border border-[#625BF6]/25 bg-[#F8F8F5] p-4 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-heading font-semibold text-[#1C201C]">
                    Recommended Decision
                  </span>
                  {customPreview.preview.decisions?.[0]?.recommended_action && (
                    <DecisionBadge
                      action={customPreview.preview.decisions[0].recommended_action}
                      showSummary
                    />
                  )}
                </div>
                {(customPreview.preview.extracted_facts || []).map((f) => (
                  <p key={f.fact_id} className="font-medium text-[#1C201C]">
                    {formatFactLine(f)}
                  </p>
                ))}
                {customPreview.preview.decisions?.[0]?.explanation && (
                  <p className="text-[#4B524B]">
                    {customPreview.preview.decisions[0].explanation}
                  </p>
                )}
                {customPreview.preview.decisions?.[0]?.recommended_action === 'REPLACE' && (
                  <label className="flex items-center gap-2 text-[#9F361C]">
                    <input
                      type="checkbox"
                      checked={customConfirmReplace}
                      onChange={(e) => setCustomConfirmReplace(e.target.checked)}
                      className="accent-[#E76F51]"
                    />
                    <span>Confirm replacing prior active memory</span>
                  </label>
                )}
                <div className="flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setCustomPreview(null)}
                    className="mm-btn-secondary rounded-lg px-3 py-1.5 font-medium"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={handleConfirmCustom}
                    className="mm-btn-primary rounded-lg px-4 py-1.5 font-semibold"
                  >
                    Apply to Demo
                  </button>
                </div>
              </div>
            )}

            {customOutcomeNote && (
              <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs font-medium text-emerald-800">
                {customOutcomeNote}
              </div>
            )}

            {customAskResult?.answer_response && (
              <div className="space-y-2 rounded-xl border border-[#1C201C]/12 bg-[#F8F8F5] p-4 text-xs">
                <p className="font-heading font-semibold text-[#1C201C]">Answer</p>
                <p className="leading-relaxed text-[#1C201C]">
                  {customAskResult.answer_response.answer}
                </p>
              </div>
            )}
          </div>
        )}
      </section>
        </>
      )}

      <ConfirmationDialog
        open={resetOpen}
        title="Reset Demo Session?"
        description="This clears only the temporary demo sandbox memories, conflicts, and progress. Your primary stored memories remain completely untouched."
        confirmLabel="Reset Demo"
        loading={resetting}
        onConfirm={handleReset}
        onCancel={() => setResetOpen(false)}
      />
    </div>
  );
}

function IngestResultView({ result, step, sessionMemories }) {
  const preview = result.analyzeRes?.preview;
  const confirmRes = result.confirmRes;

  const actualAction =
    confirmRes?.actual_actions?.[0] ||
    result.action ||
    preview?.decisions?.[0]?.recommended_action ||
    'PROCESSED';

  const decision = preview?.decisions?.[0] || result.decision || null;
  const incomingFact = preview?.extracted_facts?.[0] || decision?.incoming_memory || null;
  const related = preview?.fact_analyses?.[0]?.related_memories || [];

  const matchedExpected =
    confirmRes?.matched_expected ?? result.matchedExpected ?? null;

  // Find previous memory to show clearly (either superseded, matched related, or existing target)
  const supersededId = confirmRes?.confirmation?.applied_decisions?.[0]?.superseded_memory_id;
  const previousMem =
    sessionMemories.find((m) => m.memory_id === supersededId) ||
    (related[0]
      ? {
          entity: related[0].existing_entity,
          property: related[0].existing_property,
          value: related[0].existing_value,
          context: related[0].existing_context,
          status: related[0].existing_status,
        }
      : null);

  return (
    <div className="space-y-4">
      {/* Decision Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1C201C]/10 pb-3">
        <div className="flex items-center gap-2.5">
          <span className="text-xs font-semibold uppercase tracking-wider text-[#6B726B]">
            Decision
          </span>
          <DecisionBadge action={actualAction} showSummary />
        </div>
        {result.analyzeRes?.extraction_mode && (
          <span className="rounded-md bg-[#F8F8F5] px-2.5 py-1 text-[11px] font-medium text-[#4B524B] ring-1 ring-[#1C201C]/10">
            {result.analyzeRes.used_gemini ? 'Gemini AI Extraction' : 'Structured Extraction'}
          </span>
        )}
      </div>

      {matchedExpected === false && (
        <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
          <span>
            The reasoning engine selected <strong>{actualAction}</strong> based on the current
            demo sandbox state.
          </span>
        </div>
      )}

      {/* Incoming vs Previous */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div className="rounded-xl border border-[#625BF6]/25 bg-[#625BF6]/5 p-3.5">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#625BF6]">
            Incoming Information
          </p>
          <p className="mt-1.5 font-heading text-sm font-semibold text-[#1C201C]">
            {incomingFact
              ? formatFactLine(incomingFact, step.context)
              : step.statement_or_question}
          </p>
          {step.recommended_source_label && (
            <p className="mt-1 text-xs text-[#4B524B]">
              Source: {step.recommended_source_label.split(' (')[0]}
            </p>
          )}
        </div>

        <div className="rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-3.5">
          <div className="flex items-center justify-between gap-2">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
              Previous Memory
            </p>
            {previousMem?.status && <MemoryStatusBadge status={previousMem.status} size="sm" />}
          </div>
          <p className="mt-1.5 font-heading text-sm font-semibold text-[#1C201C]">
            {previousMem ? formatFactLine(previousMem) : 'None — no matching prior memory'}
          </p>
        </div>
      </div>

      {/* Why this decision? */}
      <div className="rounded-xl border border-[#1C201C]/10 bg-white p-3.5">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
          Why this decision?
        </p>
        <p className="mt-1 text-sm leading-relaxed text-[#1C201C]">
          {decision?.explanation ||
            'Evaluated against existing memories, context scope, temporal validity, and source reliability.'}
        </p>
      </div>

      {/* Updated Memory State */}
      <div className="space-y-2">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
          Updated Memory State
        </p>
        {sessionMemories.length === 0 ? (
          <p className="text-xs text-[#6B726B]">No memories stored in demo sandbox yet.</p>
        ) : (
          <div className="space-y-1.5">
            {sessionMemories.map((mem) => (
              <div
                key={mem.memory_id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] px-3.5 py-2.5 text-xs"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <MemoryStatusBadge status={mem.status} size="sm" />
                  <span className="rounded-md border border-[#1C201C]/10 bg-white px-2 py-0.5 text-[11px] font-medium text-[#4338CA]">
                    {formatContextSummary(mem.context)}
                  </span>
                  <span className="font-medium text-[#1C201C]">
                    {mem.entity} · {formatPropertyLabel(mem.property)}:{' '}
                    <strong className="font-semibold">{mem.value}</strong>
                  </span>
                </div>
                {mem.valid_from && (
                  <span className="font-mono text-[11px] text-[#6B726B]">
                    {mem.valid_from} → {mem.valid_until || 'Present'}
                  </span>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function QueryResultView({ result }) {
  const ans = result.askRes?.answer_response;

  if (!ans && result.answerText) {
    return (
      <div className="space-y-3">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
          Answer
        </p>
        <div className="rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-4 text-sm leading-relaxed text-[#1C201C]">
          {result.answerText}
        </div>
      </div>
    );
  }

  if (!ans) return null;

  const conflictNotes = ans.conflict_notes || [];
  const selectedMemories = ans.selected_memories || [];
  const conflictingMemories = ans.conflicting_memories || [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1C201C]/10 pb-3">
        <span className="text-xs font-semibold uppercase tracking-wider text-[#6B726B]">
          Answer
        </span>
        <span
          className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${
            ans.insufficient_evidence
              ? 'border-[#E76F51]/40 bg-orange-50 text-[#9F361C]'
              : 'border-emerald-200 bg-emerald-50 text-emerald-800'
          }`}
        >
          {ans.insufficient_evidence
            ? 'Insufficient Evidence'
            : ans.answer_mode === 'gemini_grounded'
            ? 'Grounded Gemini Answer'
            : 'Grounded Evidence Answer'}
        </span>
      </div>

      <div className="rounded-xl border border-[#625BF6]/20 bg-[#625BF6]/5 p-4 text-sm leading-relaxed text-[#1C201C]">
        {ans.answer}
      </div>

      {conflictNotes.length > 0 && (
        <div className="flex items-start gap-2.5 rounded-xl border border-[#E76F51]/40 bg-orange-50 p-3.5 text-xs text-[#9F361C]">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E76F51]" aria-hidden="true" />
          <div>
            <p className="font-semibold">Conflicting Evidence Disclosed</p>
            <ul className="mt-1 list-disc space-y-0.5 pl-4">
              {conflictNotes.map((n, i) => (
                <li key={i}>{n}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {selectedMemories.length > 0 && (
        <div className="space-y-2">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
            Supporting Evidence ({selectedMemories.length})
          </p>
          <div className="space-y-2">
            {selectedMemories.map((ev) => (
              <div
                key={ev.memory_id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] px-3.5 py-2.5 text-xs"
              >
                <div className="space-y-0.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <MemoryStatusBadge status={ev.status} size="sm" />
                    <span className="rounded-md border border-[#1C201C]/10 bg-white px-2 py-0.5 text-[11px] font-medium text-[#4338CA]">
                      {formatContextSummary(ev.context)}
                    </span>
                    <span className="font-semibold text-[#1C201C]">
                      {ev.entity} · {formatPropertyLabel(ev.property)}: {ev.value}
                    </span>
                  </div>
                  <p className="text-[#4B524B]">
                    Source: {ev.source_name || ev.source_id}
                    {ev.valid_from ? ` · Valid: ${ev.valid_from} → ${ev.valid_until || 'Present'}` : ''}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {conflictingMemories.length > 0 && (
        <div className="space-y-1.5">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#9F361C]">
            Disputed Claims Considered ({conflictingMemories.length})
          </p>
          {conflictingMemories.map((ev) => (
            <div
              key={ev.memory_id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E76F51]/35 bg-orange-50 px-3.5 py-2 text-xs text-[#9F361C]"
            >
              <span>
                {ev.entity} · {formatPropertyLabel(ev.property)}: <strong>{ev.value}</strong> ({formatContextSummary(ev.context)})
              </span>
              <MemoryStatusBadge status={ev.status} size="sm" />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
