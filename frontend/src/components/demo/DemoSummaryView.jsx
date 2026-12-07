import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Database,
  History,
  Layers,
  Network,
  RotateCcw,
  ShieldAlert,
  Sparkles,
  X,
} from 'lucide-react';
import KnowledgeGraphCanvas from '../KnowledgeGraphCanvas';
import MemoryStatusBadge from '../MemoryStatusBadge';
import DecisionBadge from '../common/DecisionBadge';
import { formatContextSummary, formatPropertyLabel } from '../../utils/formatters';

const SCENARIO_COMPARISON_META = {
  1: {
    title: 'Add Initial Memory',
    traditional: 'Standalone text chunk',
    benefit: 'Structured entity & source provenance',
  },
  2: {
    title: 'Detect Duplicate Information',
    traditional: 'Duplicate text chunk stored',
    benefit: 'Evidence merged without duplication',
  },
  3: {
    title: 'Update Existing Knowledge',
    traditional: 'Old & new versions unlinked',
    benefit: 'Updates current state; closes history',
  },
  4: {
    title: 'Handle Contradictory Information',
    traditional: 'Conflicting claims unflagged',
    benefit: 'Flags dispute without overwriting truth',
  },
  5: {
    title: 'Understand Different Contexts',
    traditional: 'Dev & prod mentions mixed',
    benefit: 'Environments isolated cleanly',
  },
  6: {
    title: 'Retrieve Current Knowledge',
    traditional: 'Multiple versions retrieved',
    benefit: 'Prioritizes current state + disclosures',
  },
  7: {
    title: 'Retrieve Historical Knowledge',
    traditional: 'No point-in-time filtering',
    benefit: 'Reconstructs Feb 2026 validity state',
  },
  8: {
    title: 'Retrieve Context-Specific Knowledge',
    traditional: 'Risk of prod bleed into dev',
    benefit: 'Scoped strictly to development',
  },
};

const DEMONSTRATED_CAPABILITIES = [
  'Conflict-aware memory management',
  'Semantic duplicate detection',
  'Historical knowledge preservation',
  'Context-aware retrieval',
  'Evidence-based answers',
  'Explainable memory decisions',
];

const KEY_BENEFIT_BADGES = [
  {
    label: 'Current truth',
    icon: CheckCircle2,
    classes: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  },
  {
    label: 'Preserved history',
    icon: History,
    classes: 'border-slate-200 bg-slate-100 text-slate-700',
  },
  {
    label: 'Context isolation',
    icon: Layers,
    classes: 'border-[#625BF6]/25 bg-[#625BF6]/8 text-[#4338CA]',
  },
  {
    label: 'Conflict awareness',
    icon: ShieldAlert,
    classes: 'border-[#E76F51]/35 bg-orange-50 text-[#9F361C]',
  },
  {
    label: 'Explainable answer',
    icon: Sparkles,
    classes: 'border-[#625BF6]/25 bg-[#625BF6]/8 text-[#4338CA]',
  },
];

const KNOWN_OPS = ['ADD', 'UPDATE', 'MERGE', 'COEXIST', 'REPLACE', 'DISPUTE', 'FLAG', 'REJECT'];

function extractOperationToken(rawOutcome) {
  if (!rawOutcome) return null;
  const upper = String(rawOutcome).trim().toUpperCase();
  const firstToken = upper.split(/[\s,:]+/)[0];
  return KNOWN_OPS.includes(firstToken) ? firstToken : null;
}

function summarizeAnswerSnippet(text, maxLen = 120) {
  if (!text) return 'Executed';
  const clean = String(text).replace(/\s+/g, ' ').trim();
  if (clean.length <= maxLen) return clean;
  return `${clean.slice(0, maxLen - 1)}…`;
}

function formatVersionDisplay(mem) {
  if (!mem) return 'Unavailable';
  const val = String(mem.value || '').trim();
  if (!val) return 'Unavailable';
  return /python/i.test(val) ? val : `Python ${val}`;
}

function FlowArrowPill({ steps, accent = 'neutral' }) {
  const pillClass =
    accent === 'purple'
      ? 'border-[#625BF6]/25 bg-[#625BF6]/8 text-[#4338CA]'
      : 'border-[#1C201C]/12 bg-white text-[#4B524B]';

  return (
    <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-semibold">
      {steps.map((label, idx) => (
        <span key={label} className="inline-flex items-center gap-1.5">
          <span className={`rounded-lg border px-2.5 py-1 ${pillClass}`}>{label}</span>
          {idx < steps.length - 1 && (
            <ArrowRight
              className={`h-3 w-3 shrink-0 ${
                accent === 'purple' ? 'text-[#625BF6]' : 'text-[#6B726B]'
              }`}
              aria-hidden="true"
            />
          )}
        </span>
      ))}
    </div>
  );
}

function MemoryStateRow({ memory }) {
  const ctxLabel = formatContextSummary(memory.context);
  return (
    <div className="flex flex-col gap-1.5 rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] px-4 py-3 text-xs sm:flex-row sm:items-center sm:justify-between">
      <div className="space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <MemoryStatusBadge status={memory.status} size="sm" />
          <span className="rounded-md border border-[#1C201C]/12 bg-white px-2 py-0.5 text-[11px] font-medium text-[#4338CA]">
            {ctxLabel}
          </span>
          <span className="font-heading text-sm font-semibold text-[#1C201C]">
            {memory.entity} · {formatPropertyLabel(memory.property)}: {memory.value}
          </span>
        </div>
        <p className="text-[#4B524B]">
          Source: <strong className="font-medium text-[#1C201C]">{memory.source_name || memory.source_id}</strong>
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-2 text-[11px] text-[#6B726B]">
        {memory.valid_from && (
          <span className="rounded-md border border-[#1C201C]/10 bg-white px-2 py-0.5 font-mono text-[#4B524B]">
            Valid: {memory.valid_from} → {memory.valid_until || 'Present'}
          </span>
        )}
      </div>
    </div>
  );
}

export default function DemoSummaryView({
  session,
  guidedSteps = [],
  completedStepNums = [],
  activeStepHistory = [],
  stepResults = {},
  evaluationBaseline = null,
  resetCounter = 0,
  busy = false,
  onBackToScenarios,
  onRestartDemo,
}) {
  const [showGraph, setShowGraph] = useState(false);

  const memories = session?.memories || [];
  const conflicts = session?.conflicts || [];
  const openConflictCount =
    session?.counts?.open_conflicts ?? conflicts.filter((c) => c.status === 'open').length;

  const getStepOutcomeForRow = (step) => {
    const live = stepResults?.[step.step_number];
    if (step.step_type === 'ingest') {
      const confirmEv = [...activeStepHistory]
        .reverse()
        .find((ev) => ev.step_number === step.step_number && ev.action_kind === 'confirm');
      const liveAction =
        live?.confirmRes?.actual_actions?.[0] ||
        live?.analyzeRes?.preview?.decisions?.[0]?.recommended_action;
      const raw = liveAction || confirmEv?.actual_outcome || '';
      const op = extractOperationToken(raw);
      return { kind: 'ingest', op, raw: raw || 'Executed' };
    }

    const queryEv = [...activeStepHistory]
      .reverse()
      .find((ev) => ev.step_number === step.step_number && ev.action_kind === 'query');
    const answerText = live?.askRes?.answer_response?.answer || queryEv?.actual_outcome || '';
    return { kind: 'query', op: null, raw: summarizeAnswerSnippet(answerText) };
  };

  // Group final sandbox memories into reviewer-friendly categories
  const currentProd = memories.filter(
    (m) => m.status === 'current' && String(m.context?.environment || '').toLowerCase() === 'production'
  );
  const currentDev = memories.filter(
    (m) => m.status === 'current' && String(m.context?.environment || '').toLowerCase() === 'development'
  );
  const historicalMemories = memories.filter((m) => m.status === 'historical');
  const disputedOrPending = memories.filter(
    (m) => m.status === 'disputed' || m.status === 'pending_review'
  );
  const categorizedIds = new Set(
    [...currentProd, ...currentDev, ...historicalMemories, ...disputedOrPending].map(
      (m) => m.memory_id
    )
  );
  const otherMemories = memories.filter((m) => !categorizedIds.has(m.memory_id));

  // Production practical question (Step 6 actual demo execution)
  const step6Result = stepResults?.[6];
  const step6Ans = step6Result?.askRes?.answer_response || null;
  const step6HistoryEv = [...activeStepHistory]
    .reverse()
    .find((ev) => ev.step_number === 6 && ev.action_kind === 'query');

  const actualProductionAnswer =
    step6Ans?.answer ||
    step6HistoryEv?.actual_outcome ||
    'Production query answer recorded in completed demo session.';
  const step6Citations = step6Ans?.selected_memories || [];
  const step6ConflictNotes = step6Ans?.conflict_notes || [];
  const step6ConflictingMemories = step6Ans?.conflicting_memories || [];

  const fallbackCitations = step6Citations.length > 0 ? step6Citations : currentProd;
  const fallbackConflicting =
    step6ConflictingMemories.length > 0 ? step6ConflictingMemories : disputedOrPending;

  // Authoritative current production memory from session / Step 6 citations
  const authoritativeProdMem =
    fallbackCitations.find((c) => c.status === 'current') || currentProd[0] || null;
  const authoritativeProdLabel = authoritativeProdMem
    ? formatVersionDisplay(authoritativeProdMem)
    : 'See session answer';

  // Build visual scenario input facts (using the active demo steps 1, 3, 5, 4)
  const stepMap = Object.fromEntries(guidedSteps.map((s) => [s.step_number, s]));
  const diagramInputs = [
    { label: 'Python 3.10', ctx: 'production', stepNum: 1 },
    { label: 'Python 3.12', ctx: 'production', stepNum: 3 },
    { label: 'Python 3.11', ctx: 'development', stepNum: 5 },
    { label: 'Python 3.11', ctx: 'production claim', stepNum: 4 },
  ];

  // Extract actual operation tokens from Scenarios 1, 3, 4, 5 for the reasoning trace chips
  const diagramOps = [1, 3, 4, 5]
    .map((num) => ({
      stepNum: num,
      outcome: stepMap[num] ? getStepOutcomeForRow(stepMap[num]) : null,
    }))
    .filter((item) => item.outcome);

  const evalDet = evaluationBaseline?.deterministic_baseline_metrics || null;
  const evalMm = evaluationBaseline?.deterministic_memorymesh_metrics || null;
  const fmtPct = (v) =>
    typeof v === 'number' && !Number.isNaN(v) ? `${(v * 100).toFixed(1)}%` : null;

  return (
    <div className="space-y-6">
      {/* 1 & 2. Demo Completion Header */}
      <section className="mm-card-elevated p-6 sm:p-7">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-3xl space-y-2">
            <div className="inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
              {completedStepNums.length} of {guidedSteps.length || 8} scenarios successfully executed
            </div>

            <h2 className="font-heading text-2xl font-bold tracking-tight text-[#1C201C] sm:text-3xl">
              Demonstration Complete
            </h2>

            <p className="text-sm text-[#4B524B]">
              Visual comparison of how a basic vector store handles evolving Server Demo facts vs.
              MemoryMesh’s conflict-aware, temporal, and context-aware session results.
            </p>
          </div>

          <button
            type="button"
            onClick={onBackToScenarios}
            className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Back to Scenarios
          </button>
        </div>

        <div className="mt-4 space-y-1.5">
          <div className="flex items-center justify-between text-xs">
            <span className="font-medium text-[#4B524B]">Live Sandbox Completion</span>
            <span className="font-semibold text-emerald-700">
              {completedStepNums.length} / {guidedSteps.length || 8} Completed
            </span>
          </div>
          <div className="h-2 w-full overflow-hidden rounded-full bg-[#F2F2ED]">
            <div
              className="h-full rounded-full bg-emerald-500 transition-all"
              style={{
                width: `${
                  guidedSteps.length > 0
                    ? Math.round((completedStepNums.length / guidedSteps.length) * 100)
                    : 100
                }%`,
              }}
            />
          </div>
        </div>
      </section>

      {/* 3. Visual Side-by-Side Comparison Diagram: "Same Scenario, Two Different Outcomes" */}
      <section className="mm-card p-6">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="font-heading text-xl font-bold text-[#1C201C]">
              Same Scenario, Two Different Outcomes
            </h3>
            <p className="text-xs text-[#6B726B]">
              4 incoming Server Demo facts processed through vector retrieval vs. structured reasoning
            </p>
          </div>
          <span className="rounded-full border border-[#1C201C]/12 bg-[#F8F8F5] px-3 py-1 text-[11px] font-medium text-[#4B524B]">
            Illustrative vector-only baseline vs. actual sandbox
          </span>
        </div>

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          {/* LEFT PANEL: Traditional Memory */}
          <div className="flex flex-col justify-between rounded-2xl border border-[#1C201C]/12 bg-[#F8F8F5] p-5">
            <div className="space-y-4">
              {/* Panel Header + Baseline Badge */}
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h4 className="font-heading text-base font-bold text-[#1C201C]">
                    Traditional Memory
                  </h4>
                  <p className="text-[11px] text-[#6B726B]">Basic vector-only retrieval</p>
                </div>
                <span className="rounded-full border border-[#1C201C]/12 bg-white px-2.5 py-0.5 text-[11px] font-medium text-[#4B524B]">
                  Illustrative vector-only baseline
                </span>
              </div>

              {/* Flow Steps */}
              <FlowArrowPill
                steps={['Incoming facts', 'Vector retrieval', 'Mixed result']}
                accent="neutral"
              />

              {/* Incoming Chunks Node */}
              <div className="rounded-xl border border-[#1C201C]/10 bg-white p-3.5">
                <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-[#6B726B]">
                  Incoming Facts (Unlinked Chunks)
                </p>
                <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                  {diagramInputs.map((item, idx) => (
                    <div
                      key={idx}
                      className="flex items-center justify-between rounded-lg border border-[#1C201C]/10 bg-[#F8F8F5] px-2.5 py-1.5 text-xs"
                    >
                      <span className="font-semibold text-[#1C201C]">{item.label}</span>
                      <span className="text-[11px] text-[#6B726B]">({item.ctx})</span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Arrow Down */}
              <div className="flex justify-center">
                <span className="inline-flex h-6 w-6 items-center justify-center rounded-full border border-[#1C201C]/12 bg-white text-[#6B726B]">
                  <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
              </div>

              {/* Vector Bucket Node showing missing structure */}
              <div className="rounded-xl border border-dashed border-[#1C201C]/20 bg-white/80 p-3.5">
                <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-[#6B726B]">
                  Vector Similarity Bucket (No Lifecycle Separation)
                </p>
                <div className="grid grid-cols-2 gap-1.5 text-[11px]">
                  {[
                    'Current unclear',
                    'History unlinked',
                    'Dev vs. prod mixed',
                    'Conflict unflagged',
                  ].map((gap) => (
                    <div
                      key={gap}
                      className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-slate-600"
                    >
                      <X className="h-3 w-3 shrink-0 text-[#C84A2A]" aria-hidden="true" />
                      <span>{gap}</span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Arrow Down */}
              <div className="flex justify-center">
                <span className="inline-flex h-6 w-6 items-center justify-center rounded-full border border-[#1C201C]/12 bg-white text-[#6B726B]">
                  <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
              </div>

              {/* Final Ambiguous Output Box */}
              <div className="rounded-xl border border-amber-300 bg-amber-50 p-4">
                <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] font-medium text-[#4B524B]">
                    “What Python version does Server Demo use in production?”
                  </span>
                  <span className="rounded-full border border-amber-300 bg-white px-2.5 py-0.5 text-[11px] font-semibold text-amber-800">
                    Ambiguous Result
                  </span>
                </div>
                <p className="font-heading text-sm font-bold text-[#1C201C]">
                  Possible answers: Python 3.10 / Python 3.12 / Python 3.11
                </p>
              </div>
            </div>

            <p className="mt-3 text-[11px] text-[#6B726B]">
              Illustrative baseline behavior — not a universal claim about every AI memory system.
              {evalDet && evalMm && fmtPct(evalDet.factual_correctness) && fmtPct(evalMm.factual_correctness) && (
                <>
                  {' '}
                  (In separate offline 120-query{' '}
                  <Link to="/evaluation" className="font-medium text-[#625BF6] hover:underline">
                    Evaluation
                  </Link>
                  : baseline <strong>{fmtPct(evalDet.factual_correctness)}</strong> vs. MemoryMesh{' '}
                  <strong>{fmtPct(evalMm.factual_correctness)}</strong>.)
                </>
              )}
            </p>
          </div>

          {/* RIGHT PANEL: MemoryMesh */}
          <div className="flex flex-col justify-between rounded-2xl border border-[#625BF6]/30 bg-white p-5 shadow-2xs">
            <div className="space-y-4">
              {/* Panel Header */}
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h4 className="font-heading text-base font-bold text-[#625BF6]">MemoryMesh</h4>
                  <p className="text-[11px] text-[#6B726B]">
                    Actual reasoning & memory state from this demo
                  </p>
                </div>
                <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800">
                  Actual Sandbox Result
                </span>
              </div>

              {/* Flow Steps */}
              <FlowArrowPill
                steps={[
                  'Incoming facts',
                  'Conflict-aware reasoning',
                  'Organized memory state',
                  'Clear answer',
                ]}
                accent="purple"
              />

              {/* Conflict-Aware Reasoning Operations Node (actual ops from session) */}
              <div className="rounded-xl border border-[#625BF6]/25 bg-[#625BF6]/6 p-3.5">
                <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-[#625BF6]">
                  Conflict-Aware Reasoning Operations Executed
                </p>
                <div className="flex flex-wrap items-center gap-2">
                  {diagramOps.map(({ stepNum, outcome }) => (
                    <div
                      key={stepNum}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-[#625BF6]/20 bg-white px-2.5 py-1 text-[11px]"
                    >
                      <span className="font-mono font-semibold text-[#6B726B]">#{stepNum}</span>
                      {outcome.op ? (
                        <DecisionBadge action={outcome.op} size="sm" />
                      ) : (
                        <span className="font-semibold text-[#1C201C]">{outcome.raw}</span>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              {/* Arrow Down */}
              <div className="flex justify-center">
                <span className="inline-flex h-6 w-6 items-center justify-center rounded-full border border-[#625BF6]/25 bg-[#625BF6]/10 text-[#625BF6]">
                  <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
              </div>

              {/* Organized Memory State Groups (using actual session memories) */}
              <div className="rounded-xl border border-[#1C201C]/12 bg-[#F8F8F5] p-3.5">
                <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-[#6B726B]">
                  Organized Sandbox Memory State
                </p>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {/* Current Production */}
                  <div className="flex items-center justify-between gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs">
                    <span className="font-semibold text-emerald-900">Current Production</span>
                    <span className="font-heading font-bold text-emerald-800">
                      → {currentProd[0] ? formatVersionDisplay(currentProd[0]) : 'None'}
                    </span>
                  </div>

                  {/* Historical Production */}
                  <div className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
                    <span className="font-semibold text-slate-700">Historical Production</span>
                    <span className="font-heading font-bold text-slate-800">
                      →{' '}
                      {historicalMemories[0]
                        ? formatVersionDisplay(historicalMemories[0])
                        : 'None'}
                    </span>
                  </div>

                  {/* Current Development */}
                  <div className="flex items-center justify-between gap-2 rounded-lg border border-[#625BF6]/25 bg-[#625BF6]/8 px-3 py-2 text-xs">
                    <span className="font-semibold text-[#4338CA]">Current Development</span>
                    <span className="font-heading font-bold text-[#1C201C]">
                      → {currentDev[0] ? formatVersionDisplay(currentDev[0]) : 'None'}
                    </span>
                  </div>

                  {/* Disputed Production Claim */}
                  <div className="flex items-center justify-between gap-2 rounded-lg border border-[#E76F51]/35 bg-orange-50 px-3 py-2 text-xs">
                    <span className="font-semibold text-[#9F361C]">Disputed Production Claim</span>
                    <span className="font-heading font-bold text-[#9F361C]">
                      →{' '}
                      {disputedOrPending[0]
                        ? formatVersionDisplay(disputedOrPending[0])
                        : 'None'}
                    </span>
                  </div>
                </div>
              </div>

              {/* Arrow Down */}
              <div className="flex justify-center">
                <span className="inline-flex h-6 w-6 items-center justify-center rounded-full border border-emerald-200 bg-emerald-50 text-emerald-700">
                  <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
              </div>

              {/* Clear Answer Box */}
              <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4">
                <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] font-medium text-[#4B524B]">
                    “What Python version does Server Demo use in production?”
                  </span>
                  <span className="rounded-full border border-emerald-200 bg-white px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800">
                    Clear Answer
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <p className="font-heading text-base font-bold text-[#1C201C]">
                    Answer: {authoritativeProdLabel}
                  </p>
                  {openConflictCount > 0 && (
                    <span className="rounded-md border border-[#E76F51]/35 bg-orange-50 px-2 py-0.5 text-[11px] font-medium text-[#9F361C]">
                      {openConflictCount} conflict disclosed (
                      {disputedOrPending[0]
                        ? formatVersionDisplay(disputedOrPending[0])
                        : 'pending review'}
                      )
                    </span>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Compact Benefit Badges Strip */}
        <div className="mt-5 flex flex-wrap items-center justify-center gap-2 border-t border-[#1C201C]/10 pt-4">
          {KEY_BENEFIT_BADGES.map((badge) => {
            const Icon = badge.icon;
            return (
              <span
                key={badge.label}
                className={`inline-flex items-center gap-1.5 rounded-full border px-3.5 py-1.5 text-xs font-semibold ${badge.classes}`}
              >
                <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                {badge.label}
              </span>
            );
          })}
        </div>
      </section>

      {/* 4. Scenario-Wise Results */}
      <section className="mm-card overflow-hidden">
        <div className="border-b border-[#1C201C]/10 px-6 py-4">
          <h3 className="font-heading text-lg font-bold text-[#1C201C]">
            Scenario-Wise Results
          </h3>
          <p className="text-xs text-[#6B726B]">
            Actual operations and answers executed in this demo session
          </p>
        </div>

        {/* Mobile Cards */}
        <div className="divide-y divide-[#1C201C]/8 bg-white md:hidden">
          {guidedSteps.map((step) => {
            const meta = SCENARIO_COMPARISON_META[step.step_number] || {
              title: step.title,
              traditional: 'Vector similarity lookup',
              benefit: step.explanation,
            };
            const outcome = getStepOutcomeForRow(step);
            return (
              <div key={step.step_number} className="space-y-1.5 px-4 py-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-[#1C201C]">
                    {step.step_number}. {meta.title}
                  </span>
                  {outcome.kind === 'ingest' && outcome.op ? (
                    <DecisionBadge action={outcome.op} size="sm" />
                  ) : null}
                </div>
                <p className="text-[#4B524B]">
                  <span className="font-medium text-[#1C201C]">Actual: </span>
                  {outcome.kind === 'ingest' && outcome.op ? outcome.op : outcome.raw}
                </p>
                <p className="text-[#6B726B]">
                  <span className="font-medium text-[#4B524B]">Traditional (Illustrative): </span>
                  {meta.traditional}
                </p>
                <p className="text-emerald-800">
                  <span className="font-medium">Benefit: </span>
                  {meta.benefit}
                </p>
              </div>
            );
          })}
        </div>

        {/* Desktop Table */}
        <div className="hidden overflow-x-auto md:block">
          <table className="min-w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-[#1C201C]/10 bg-[#F8F8F5] text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
                <th className="px-5 py-3">Scenario</th>
                <th className="px-4 py-3">Traditional Memory Behavior (Illustrative)</th>
                <th className="px-4 py-3">Actual MemoryMesh Result</th>
                <th className="px-5 py-3">Benefit</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1C201C]/8 bg-white">
              {guidedSteps.map((step) => {
                const meta = SCENARIO_COMPARISON_META[step.step_number] || {
                  title: step.title,
                  traditional: 'Vector similarity lookup',
                  benefit: step.explanation,
                };
                const outcome = getStepOutcomeForRow(step);
                return (
                  <tr key={step.step_number} className="align-top hover:bg-[#F8F8F5]/70">
                    <td className="whitespace-nowrap px-5 py-3 font-semibold text-[#1C201C]">
                      {step.step_number}. {meta.title}
                    </td>
                    <td className="px-4 py-3 text-[#4B524B]">{meta.traditional}</td>
                    <td className="px-4 py-3">
                      {outcome.kind === 'ingest' && outcome.op ? (
                        <DecisionBadge action={outcome.op} size="sm" showSummary />
                      ) : outcome.kind === 'ingest' ? (
                        <span className="font-medium text-[#1C201C]">{outcome.raw}</span>
                      ) : (
                        <span className="leading-relaxed text-[#1C201C]">{outcome.raw}</span>
                      )}
                    </td>
                    <td className="px-5 py-3 text-[#1C201C]">{meta.benefit}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* 5. Final Memory State */}
      <section className="mm-card p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="font-heading text-lg font-bold text-[#1C201C]">
              Final Sandbox Memory State
            </h3>
            <p className="text-xs text-[#6B726B]">
              Active records, provenance sources, open conflicts, and validity periods
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold ${
                openConflictCount > 0
                  ? 'border-[#E76F51]/40 bg-orange-50 text-[#9F361C]'
                  : 'border-emerald-200 bg-emerald-50 text-emerald-800'
              }`}
            >
              <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
              Open Conflicts: {openConflictCount}
            </span>

            <button
              type="button"
              onClick={() => setShowGraph((v) => !v)}
              aria-expanded={showGraph}
              className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-3.5 py-1.5 text-xs font-semibold"
            >
              <Network className="h-3.5 w-3.5 text-[#625BF6]" aria-hidden="true" />
              View Knowledge Graph
              {showGraph ? (
                <ChevronUp className="h-3.5 w-3.5 text-[#6B726B]" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5 text-[#6B726B]" />
              )}
            </button>
          </div>
        </div>

        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="space-y-2">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-800">
                Current Production Memory ({currentProd.length})
              </p>
              {currentProd.length > 0 ? (
                currentProd.map((m) => <MemoryStateRow key={m.memory_id} memory={m} />)
              ) : (
                <p className="rounded-xl border border-dashed border-[#1C201C]/15 p-3 text-xs text-[#6B726B]">
                  No active production memory recorded.
                </p>
              )}
            </div>

            <div className="space-y-2">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[#4338CA]">
                Current Development Memory ({currentDev.length})
              </p>
              {currentDev.length > 0 ? (
                currentDev.map((m) => <MemoryStateRow key={m.memory_id} memory={m} />)
              ) : (
                <p className="rounded-xl border border-dashed border-[#1C201C]/15 p-3 text-xs text-[#6B726B]">
                  No active development memory recorded.
                </p>
              )}
            </div>
          </div>

          <div className="space-y-2">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-600">
              Historical Memory Preserved ({historicalMemories.length})
            </p>
            {historicalMemories.length > 0 ? (
              <div className="space-y-2">
                {historicalMemories.map((m) => (
                  <MemoryStateRow key={m.memory_id} memory={m} />
                ))}
              </div>
            ) : (
              <p className="rounded-xl border border-dashed border-[#1C201C]/15 p-3 text-xs text-[#6B726B]">
                No historical memories in sandbox.
              </p>
            )}
          </div>

          {disputedOrPending.length > 0 && (
            <div className="space-y-2">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[#9F361C]">
                Disputed or Pending-Review Claims ({disputedOrPending.length})
              </p>
              <div className="space-y-2">
                {disputedOrPending.map((m) => (
                  <MemoryStateRow key={m.memory_id} memory={m} />
                ))}
              </div>
            </div>
          )}

          {otherMemories.length > 0 && (
            <div className="space-y-2">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
                Additional Sandbox Records ({otherMemories.length})
              </p>
              <div className="space-y-2">
                {otherMemories.map((m) => (
                  <MemoryStateRow key={m.memory_id} memory={m} />
                ))}
              </div>
            </div>
          )}
        </div>

        {showGraph && (
          <div className="mt-5 border-t border-[#1C201C]/10 pt-5">
            <KnowledgeGraphCanvas
              graph={session?.graph}
              heightClass="h-[420px]"
              resetKey={`${session?.session_id}-summary-${resetCounter}`}
              emptyMessage="No graph nodes in sandbox."
            />
          </div>
        )}
      </section>

      {/* 6. Grounded Evidence & Conflict Audit for the Production Question */}
      <section className="mm-card p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#625BF6]">
              Practical Question Evidence
            </p>
            <h3 className="font-heading text-lg font-bold text-[#1C201C]">
              “What Python version does Server Demo use in production?”
            </h3>
          </div>
          <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-800">
            Actual Demo Session Answer
          </span>
        </div>

        <div className="space-y-3.5">
          <div className="rounded-xl border border-[#625BF6]/20 bg-[#625BF6]/5 p-4 text-sm leading-relaxed text-[#1C201C]">
            {actualProductionAnswer}
          </div>

          {step6ConflictNotes.length > 0 && (
            <div className="flex items-start gap-2 rounded-xl border border-[#E76F51]/40 bg-orange-50 p-3 text-xs text-[#9F361C]">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E76F51]" aria-hidden="true" />
              <div>
                <p className="font-semibold">Unresolved Conflict Disclosed</p>
                <ul className="mt-1 list-disc space-y-0.5 pl-4">
                  {step6ConflictNotes.map((note, idx) => (
                    <li key={idx}>{note}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 gap-3 text-xs lg:grid-cols-3">
            {fallbackCitations.length > 0 && (
              <div className="space-y-1.5">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
                  Supporting Citations
                </p>
                {fallbackCitations.map((c) => (
                  <div
                    key={c.memory_id}
                    className="rounded-lg border border-[#1C201C]/10 bg-[#F8F8F5] px-3 py-2"
                  >
                    <div className="flex flex-wrap items-center gap-1.5">
                      <MemoryStatusBadge status={c.status} size="sm" />
                      <span className="font-semibold text-[#1C201C]">
                        {c.entity}: {c.value}
                      </span>
                    </div>
                    <p className="mt-0.5 text-[#4B524B]">
                      {formatContextSummary(c.context)} · {c.source_name || c.source_id}
                    </p>
                  </div>
                ))}
              </div>
            )}

            {fallbackConflicting.length > 0 && (
              <div className="space-y-1.5">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[#9F361C]">
                  Disputed Claims Disclosed
                </p>
                {fallbackConflicting.map((c) => (
                  <div
                    key={c.memory_id}
                    className="rounded-lg border border-[#E76F51]/30 bg-orange-50 px-3 py-2 text-[#9F361C]"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-1.5">
                      <span className="font-semibold">
                        {c.entity}: {c.value}
                      </span>
                      <MemoryStatusBadge status={c.status} size="sm" />
                    </div>
                    <p className="mt-0.5">{c.source_name || c.source_id}</p>
                  </div>
                ))}
              </div>
            )}

            {historicalMemories.length > 0 && (
              <div className="space-y-1.5">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
                  Historical Provenance
                </p>
                {historicalMemories.map((h) => (
                  <div
                    key={h.memory_id}
                    className="rounded-lg border border-[#1C201C]/10 bg-[#F8F8F5] px-3 py-2 text-[#4B524B]"
                  >
                    <p className="font-semibold text-[#1C201C]">
                      Prior: {h.value} ({formatContextSummary(h.context)})
                    </p>
                    {h.valid_from && (
                      <p className="mt-0.5 font-mono text-[11px]">
                        {h.valid_from} → {h.valid_until || 'Present'}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </section>

      {/* 7. Final Innovation Statement */}
      <section className="rounded-2xl border border-[#625BF6]/25 bg-[#625BF6]/6 p-6 sm:p-7">
        <div className="mx-auto max-w-3xl space-y-5 text-center">
          <div className="inline-flex items-center gap-1.5 rounded-full bg-white px-3 py-1 text-xs font-semibold text-[#625BF6] shadow-2xs ring-1 ring-[#625BF6]/15">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            Core Innovation
          </div>

          <blockquote className="font-heading text-xl font-bold leading-snug text-[#1C201C] sm:text-2xl">
            “MemoryMesh doesn’t just remember information. It reasons about what to remember, what
            to update, what to preserve and what to question.”
          </blockquote>

          <div className="grid grid-cols-1 gap-2.5 pt-1 text-left sm:grid-cols-2 lg:grid-cols-3">
            {DEMONSTRATED_CAPABILITIES.map((cap) => (
              <div
                key={cap}
                className="flex items-center gap-2 rounded-xl border border-[#1C201C]/10 bg-white px-3.5 py-2.5 text-xs font-medium text-[#1C201C]"
              >
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
                <span>{cap}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 8. Final Actions */}
      <section className="mm-card flex flex-col items-center justify-between gap-4 p-5 sm:flex-row">
        <p className="text-xs text-[#4B524B]">
          Note: This demonstration ran in a private sandbox.{' '}
          <strong className="font-medium text-[#1C201C]">Explore Memories</strong> opens your
          primary database without sandbox records.
        </p>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={busy}
            onClick={onRestartDemo}
            className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-xs font-semibold disabled:opacity-50"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            Restart Demo
          </button>

          <Link
            to="/evaluation"
            className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-xs font-semibold"
          >
            <BarChart3 className="h-3.5 w-3.5 text-[#625BF6]" aria-hidden="true" />
            View Evaluation
          </Link>

          <Link
            to="/explorer"
            className="mm-btn-primary inline-flex items-center gap-1.5 rounded-xl px-5 py-2.5 text-xs font-semibold"
          >
            <Database className="h-3.5 w-3.5" aria-hidden="true" />
            Explore Memories
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>
      </section>
    </div>
  );
}
