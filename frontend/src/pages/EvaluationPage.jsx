import { useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  Download,
  Play,
  RefreshCw,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import PageHeader from '../components/PageHeader';
import ErrorState from '../components/common/ErrorState';
import LoadingSkeleton from '../components/common/LoadingSkeleton';
import { useToast } from '../components/common/ToastContext';
import {
  exportEvaluationResults,
  getLatestEvaluation,
  runEvaluationBenchmarks,
} from '../services/phase6Service';
import { formatDateTime } from '../utils/formatters';
import { formatErrorDetails } from '../utils/phase6Helpers';

const DECISION_OPS = [
  'ADD',
  'UPDATE',
  'MERGE',
  'COEXIST',
  'REPLACE',
  'REJECT',
  'DISPUTE',
  'FLAG',
];

function fmtPct(v) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return null;
  return `${(Number(v) * 100).toFixed(1)}%`;
}

function fmtMs(v) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return null;
  return `${Number(v).toFixed(1)} ms`;
}

function MeasurementStatusBadge({ status }) {
  if (status === 'measured') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-800">
        Measured
      </span>
    );
  }
  if (status === 'pending') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[11px] font-medium text-amber-800">
        Pending
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-600">
      Unavailable
    </span>
  );
}

function BenchmarkKindBadge({ kind }) {
  if (kind === 'live_gemini') {
    return (
      <span className="rounded-md border border-[#625BF6]/30 bg-[#625BF6]/10 px-2 py-0.5 text-[11px] font-medium text-[#4338CA]">
        Live Gemini
      </span>
    );
  }
  if (kind === 'offline') {
    return (
      <span className="rounded-md border border-[#1C201C]/12 bg-[#F8F8F5] px-2 py-0.5 text-[11px] font-medium text-[#4B524B]">
        Offline Benchmark
      </span>
    );
  }
  return (
    <span className="rounded-md border border-slate-200 bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">
      Not Instrumented
    </span>
  );
}

export default function EvaluationPage() {
  const { pushToast } = useToast();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [exporting, setExporting] = useState('');
  const [error, setError] = useState(null);

  const [comparisonView, setComparisonView] = useState('offline'); // 'offline' | 'live_gemini'
  const [showTechnical, setShowTechnical] = useState(false);
  const [splitFilter, setSplitFilter] = useState('all');
  const [domainFilter, setDomainFilter] = useState('all');
  const [pipelineFilter, setPipelineFilter] = useState('all');

  const fetchLatest = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getLatestEvaluation();
      setData(res);
    } catch (err) {
      setError(formatErrorDetails(err, 'Failed to load evaluation results.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLatest();
  }, []);

  const handleRunEvaluation = async () => {
    setRunning(true);
    setError(null);
    try {
      const res = await runEvaluationBenchmarks('quick');
      setData(res);
      pushToast({
        title: 'Evaluation complete',
        description: 'Measured benchmark results updated from isolated test runs.',
        tone: 'success',
      });
    } catch (err) {
      const msg = formatErrorDetails(err, 'Evaluation execution failed.');
      setError(msg);
      pushToast({ title: 'Evaluation failed', description: msg, tone: 'error' });
    } finally {
      setRunning(false);
    }
  };

  const handleExport = async (fmt) => {
    setExporting(fmt);
    try {
      const blob = await exportEvaluationResults(fmt);
      const ext = fmt === 'markdown' ? 'md' : fmt;
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `memorymesh_evaluation.${ext}`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      pushToast({
        title: `Exported ${fmt.toUpperCase()}`,
        description: `Downloaded memorymesh_evaluation.${ext}`,
        tone: 'success',
      });
    } catch (err) {
      pushToast({
        title: 'Export failed',
        description: formatErrorDetails(err, 'Unable to export results.'),
        tone: 'error',
      });
    } finally {
      setExporting('');
    }
  };

  const isEvaluated = data?.status === 'evaluated' && data?.phase4 && data?.phase5;
  const p4 = data?.phase4 || {};
  const p5mm = data?.phase5?.memorymesh_phase5 || {};
  const p5base = data?.phase5?.baseline_vector_rag || {};
  const p5cases = Array.isArray(data?.phase5?.per_case_comparison)
    ? data.phase5.per_case_comparison
    : [];

  const p7 = data?.phase7 || null;
  const p7Ext = p7?.extraction || null;
  const p7Dec = p7?.decisions || null;
  const p7Con = p7?.contradictions || null;
  const p7Ret = p7?.retrieval || null;
  const p7Ans = p7?.answers || null;
  const p7Base = p7?.baseline_comparison || null;
  const p7Perf = p7?.performance || null;
  const p7Sec = p7?.security || null;

  const liveExt = p7Ext?.live_gemini_extraction || null;
  const liveQa = p7Ans?.live_gemini_sample || null;

  // Build unified benchmark summary table rows (distinguishing measured, unavailable, pending, offline, live Gemini)
  const benchmarkRows = useMemo(() => {
    if (!isEvaluated) return [];

    const offExt = p7Ext?.mocked_extraction;
    const decAcc =
      p7Dec?.overall?.decision_classification_accuracy ?? p4.decision_accuracy;
    const conF1 =
      p7Con?.overall?.contradiction_binary_metrics?.f1 ?? p4.conflict_f1;
    const conPrec =
      p7Con?.overall?.contradiction_binary_metrics?.precision ?? p4.conflict_precision;
    const conRec =
      p7Con?.overall?.contradiction_binary_metrics?.recall ?? p4.conflict_recall;
    const tempAcc =
      p7Dec?.temporal_metrics?.temporal_decision_accuracy ?? p4.temporal_accuracy;
    const histQaAcc =
      p7Ans?.memorymesh_deterministic_metrics?.historical_accuracy ??
      p5mm.historical_accuracy;
    const ctxAcc =
      p7Dec?.context_metrics?.context_classification_accuracy ?? p4.context_accuracy;
    const retAcc = p7Ret?.overall_accuracy;
    const retMrr = p7Ret?.mrr;
    const citAcc =
      p7Ans?.memorymesh_deterministic_metrics?.citation_correctness ??
      p5mm.citation_correctness;
    const abstRate =
      p7Ans?.memorymesh_deterministic_metrics?.appropriate_abstention_rate;
    const qaMeanMs =
      p7Perf?.stage_profiling?.warm_steady_state_n25?.end_to_end_qa?.mean_ms ??
      p5mm.avg_retrieval_latency_ms;
    const qaP95Ms =
      p7Perf?.stage_profiling?.warm_steady_state_n25?.end_to_end_qa?.p95_ms;
    const ingestMeanMs =
      p7Perf?.stage_profiling?.warm_steady_state_n25?.end_to_end_ingestion?.mean_ms;

    return [
      {
        capability: 'Fact Extraction Accuracy (Offline)',
        kind: 'offline',
        status: offExt ? 'measured' : 'unavailable',
        result: offExt
          ? `${fmtPct(offExt.entity_extraction_accuracy)} entity/value · ${fmtPct(offExt.complete_case_exact_match)} exact match`
          : 'Unavailable',
        scope: offExt ? `${offExt.cases_evaluated} test cases` : 'Not in quick run',
      },
      {
        capability: 'Fact Extraction Accuracy (Live Gemini)',
        kind: 'live_gemini',
        status: liveExt?.executed ? 'measured' : liveExt ? 'pending' : 'unavailable',
        result: liveExt?.executed
          ? `${fmtPct(liveExt.entity_accuracy)} entity/prop/val · ${fmtPct(liveExt.exact_fact_accuracy)} exact`
          : 'Unavailable',
        scope: liveExt?.executed
          ? `${liveExt.cases_attempted} cases (${liveExt.model})`
          : 'Requires live Gemini run',
      },
      {
        capability: 'Memory Operation Accuracy',
        kind: 'offline',
        status: decAcc !== undefined && decAcc !== null ? 'measured' : 'unavailable',
        result: fmtPct(decAcc) || 'Unavailable',
        scope: `${p7Dec?.dataset_size ?? p4.total_scenarios ?? 18} scenarios (8 operations)`,
      },
      {
        capability: 'Contradiction Detection',
        kind: 'offline',
        status: conF1 !== undefined && conF1 !== null ? 'measured' : 'unavailable',
        result: conF1 !== undefined
          ? `F1 ${fmtPct(conF1)} (P ${fmtPct(conPrec)}, R ${fmtPct(conRec)})`
          : 'Unavailable',
        scope: `${p7Con?.dataset_size ?? p4.total_scenarios ?? 18} cases`,
      },
      {
        capability: 'Temporal Reasoning',
        kind: 'offline',
        status: tempAcc !== undefined && tempAcc !== null ? 'measured' : 'unavailable',
        result: `${fmtPct(tempAcc)} decisions · ${fmtPct(histQaAcc)} point-in-time QA`,
        scope: p7Dec?.temporal_metrics
          ? `${p7Dec.temporal_metrics.total_temporal_cases} temporal cases`
          : 'Temporal benchmark subset',
      },
      {
        capability: 'Context-Aware Retrieval',
        kind: 'offline',
        status: ctxAcc !== undefined && ctxAcc !== null ? 'measured' : 'unavailable',
        result: retAcc !== undefined
          ? `${fmtPct(retAcc)} retrieval (MRR ${Number(retMrr).toFixed(3)}) · ${fmtPct(ctxAcc)} context`
          : `${fmtPct(p5mm.context_accuracy)} QA · ${fmtPct(ctxAcc)} context`,
        scope: p7Ret ? `${p7Ret.total_questions} queries (${p7Ret.corpus_memories} memories)` : 'Quick QA suite',
      },
      {
        capability: 'Evidence & Citation Validation',
        kind: 'offline',
        status: citAcc !== undefined && citAcc !== null ? 'measured' : 'unavailable',
        result: abstRate !== undefined
          ? `${fmtPct(citAcc)} valid citations · ${fmtPct(abstRate)} abstention`
          : `${fmtPct(citAcc)} valid citations`,
        scope: `${p7Ans?.total_questions ?? data?.phase5?.evaluation_scope?.total_queries ?? 16} queries`,
      },
      {
        capability: 'Live Gemini Grounded QA',
        kind: 'live_gemini',
        status: liveQa?.executed ? 'measured' : liveQa ? 'pending' : 'unavailable',
        result: liveQa?.executed
          ? `${fmtPct(liveQa.memorymesh_live_metrics?.factual_correctness)} factual vs ${fmtPct(liveQa.baseline_rag_live_metrics?.factual_correctness)} Baseline RAG (${fmtPct(liveQa.memorymesh_live_metrics?.citation_correctness)} citations)`
          : 'Unavailable',
        scope: liveQa?.executed
          ? `${liveQa.sample_size} held-out queries (${liveQa.model})`
          : 'Requires live Gemini run',
      },
      {
        capability: 'End-to-End Latency (Offline Stack)',
        kind: 'offline',
        status: qaMeanMs !== undefined && qaMeanMs !== null ? 'measured' : 'unavailable',
        result: qaP95Ms !== undefined
          ? `QA ${fmtMs(qaMeanMs)} mean (${fmtMs(qaP95Ms)} P95) · Ingest ${fmtMs(ingestMeanMs)}`
          : `QA ${fmtMs(qaMeanMs)} avg`,
        scope: p7Perf ? '25-run steady-state CPU profile' : 'Quick suite average',
      },
      {
        capability: 'End-to-End Latency (Live Gemini)',
        kind: 'live_gemini',
        status: liveQa?.executed && liveQa?.memorymesh_latency ? 'measured' : 'unavailable',
        result: liveQa?.memorymesh_latency
          ? `QA ${fmtMs(liveQa.memorymesh_latency.mean_ms)} mean · Extraction ${fmtMs(liveExt?.latency?.mean_ms)} mean`
          : 'Unavailable',
        scope: liveQa?.executed ? `${liveQa.sample_size} live API calls` : 'Not executed',
      },
      {
        capability: 'Security & Prompt-Injection Checks',
        kind: 'offline',
        status: p7Sec ? 'measured' : 'unavailable',
        result: p7Sec ? `${p7Sec.passed_cases} / ${p7Sec.total_cases} passed (${fmtPct(p7Sec.pass_rate)})` : 'Unavailable',
        scope: p7Sec ? `${p7Sec.total_cases} security vectors` : 'Full benchmark only',
      },
      {
        capability: 'Token Consumption',
        kind: 'uninstrumented',
        status: 'unavailable',
        result: 'Not measured in current benchmark artifacts',
        scope: 'Token telemetry not recorded',
      },
    ];
  }, [isEvaluated, p7Ext, liveExt, p7Dec, p4, p7Con, p7Ans, p5mm, p7Ret, liveQa, p7Perf, p7Sec, data]);

  // Comparison chart data (Offline vs Live Gemini toggle)
  const comparisonChartData = useMemo(() => {
    if (!isEvaluated) return [];
    const useLive = comparisonView === 'live_gemini' && liveQa?.executed;
    const mmSrc = useLive
      ? liveQa.memorymesh_live_metrics
      : p7Ans?.memorymesh_deterministic_metrics || p5mm;
    const baseSrc = useLive
      ? liveQa.baseline_rag_live_metrics
      : p7Base?.deterministic_baseline_metrics || p5base;

    return [
      {
        metric: 'Factual',
        MemoryMesh: Number(((mmSrc.factual_correctness ?? 0) * 100).toFixed(1)),
        BaselineRAG: Number(((baseSrc.factual_correctness ?? 0) * 100).toFixed(1)),
      },
      {
        metric: 'Current',
        MemoryMesh: Number(((mmSrc.current_fact_accuracy ?? 0) * 100).toFixed(1)),
        BaselineRAG: Number(((baseSrc.current_fact_accuracy ?? 0) * 100).toFixed(1)),
      },
      {
        metric: 'Historical',
        MemoryMesh: Number(((mmSrc.historical_accuracy ?? 0) * 100).toFixed(1)),
        BaselineRAG: Number(((baseSrc.historical_accuracy ?? 0) * 100).toFixed(1)),
      },
      {
        metric: 'Context',
        MemoryMesh: Number(((mmSrc.context_accuracy ?? 0) * 100).toFixed(1)),
        BaselineRAG: Number(((baseSrc.context_accuracy ?? 0) * 100).toFixed(1)),
      },
      {
        metric: 'Citations',
        MemoryMesh: Number(((mmSrc.citation_correctness ?? 0) * 100).toFixed(1)),
        BaselineRAG: Number(((baseSrc.citation_correctness ?? 0) * 100).toFixed(1)),
      },
      {
        metric: 'Abstention',
        MemoryMesh: Number(
          (((mmSrc.appropriate_abstention_rate ?? mmSrc.conflict_aware_accuracy) ?? 0) * 100).toFixed(1)
        ),
        BaselineRAG: Number(
          (((baseSrc.appropriate_abstention_rate ?? baseSrc.conflict_aware_accuracy) ?? 0) * 100).toFixed(1)
        ),
      },
    ];
  }, [isEvaluated, comparisonView, liveQa, p7Ans, p7Base, p5mm, p5base]);

  const ablationChartData = useMemo(() => {
    const ab = p7Ret?.ablation_study;
    if (Array.isArray(ab) && ab.length > 0) {
      return ab.map((item, idx) => {
        const rawConfig = String(item.configuration || `Config ${idx + 1}`);
        const cleanLabel = rawConfig.replace(/\bPhase\s+\d+\s*/gi, '').trim();
        let shortStep = `Step ${idx + 1}`;
        if (/vector/i.test(cleanLabel) && !/hybrid/i.test(cleanLabel)) shortStep = 'Vector Only';
        else if (/unfiltered/i.test(cleanLabel)) shortStep = 'Hybrid Raw';
        else if (/temporal/i.test(cleanLabel)) shortStep = '+ Temporal';
        else if (/context/i.test(cleanLabel)) shortStep = '+ Context';
        else if (/conflict/i.test(cleanLabel)) shortStep = '+ Conflict';
        else if (/full/i.test(cleanLabel)) shortStep = 'Full Pipeline';
        return {
          step: shortStep,
          label: cleanLabel,
          accuracy: Number(((item.accuracy ?? 0) * 100).toFixed(1)),
        };
      });
    }
    return [];
  }, [p7Ret]);

  const scalabilityChartData = useMemo(() => {
    const tiers = p7Perf?.scalability_tiers;
    if (!Array.isArray(tiers)) return [];
    return tiers.map((t) => ({
      records: `${t.dataset_size}`,
      RetrievalP95: Number(t.retrieval_pipeline_latency?.p95_ms ?? 0),
      SemanticP95: Number(t.semantic_search_latency?.p95_ms ?? 0),
    }));
  }, [p7Perf]);

  const filteredFailures = useMemo(() => {
    const all = p7?.failed_cases_summary?.cases || [];
    return all.filter((item) => {
      if (splitFilter !== 'all' && item.split !== splitFilter) return false;
      if (domainFilter !== 'all' && item.domain !== domainFilter) return false;
      if (pipelineFilter !== 'all' && item.pipeline !== pipelineFilter) return false;
      return true;
    });
  }, [p7, splitFilter, domainFilter, pipelineFilter]);

  const domains = useMemo(() => {
    const dSet = new Set();
    if (p7Dec?.by_domain) Object.keys(p7Dec.by_domain).forEach((d) => dSet.add(d));
    return Array.from(dSet).sort();
  }, [p7Dec]);

  const decisionConfusion = p7Dec?.overall?.confusion_matrix || null;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader
        title="Evaluation"
        subtitle="Measured accuracy, contradiction handling, temporal/context retrieval, and latency across offline benchmarks and live Gemini runs."
        badge={
          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold ${
              isEvaluated
                ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                : 'border-amber-200 bg-amber-50 text-amber-800'
            }`}
          >
            {isEvaluated ? (
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
            ) : (
              <Clock className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />
            )}
            {isEvaluated ? 'Measured Results Loaded' : 'Pending Evaluation'}
          </span>
        }
        actions={
          <button
            type="button"
            disabled={running}
            onClick={handleRunEvaluation}
            className="mm-btn-primary inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold disabled:opacity-50"
          >
            {running ? (
              <RefreshCw className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <Play className="h-4 w-4" aria-hidden="true" />
            )}
            {running ? 'Running Evaluation...' : 'Run Quick Evaluation'}
          </button>
        }
      />

      {error && (
        <ErrorState title="Evaluation error" message={error} onRetry={fetchLatest} />
      )}

      {loading ? (
        <LoadingSkeleton variant="cards" rows={4} />
      ) : !isEvaluated ? (
        <div className="mm-card p-10 text-center">
          <AlertCircle className="mx-auto h-8 w-8 text-[#625BF6]" />
          <h2 className="mt-3 font-heading text-base font-bold text-[#1C201C]">
            Pending Evaluation
          </h2>
          <p className="mx-auto mt-1 max-w-md text-xs text-[#4B524B]">
            No benchmark results are currently loaded. Click{' '}
            <strong>Run Quick Evaluation</strong> to measure performance in isolated stores.
          </p>
        </div>
      ) : (
        <>
          {/* Benchmark Summary Table */}
          <section className="mm-card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1C201C]/10 bg-[#F8F8F5] px-5 py-3.5">
              <div>
                <h2 className="font-heading text-base font-bold text-[#1C201C]">
                  Benchmark Summary
                </h2>
                <p className="text-xs text-[#6B726B]">
                  Last measured run: {formatDateTime(data.executed_at)}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <MeasurementStatusBadge status="measured" />
                <MeasurementStatusBadge status="unavailable" />
                <MeasurementStatusBadge status="pending" />
              </div>
            </div>

            <div className="divide-y divide-[#1C201C]/8 bg-white md:hidden">
              {benchmarkRows.map((row) => (
                <div key={row.capability} className="space-y-1.5 px-4 py-3 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-[#1C201C]">{row.capability}</span>
                    <MeasurementStatusBadge status={row.status} />
                  </div>
                  <p className="font-medium text-[#1C201C]">{row.result}</p>
                  <div className="flex flex-wrap items-center gap-2 text-[11px] text-[#6B726B]">
                    <BenchmarkKindBadge kind={row.kind} />
                    <span>{row.scope}</span>
                  </div>
                </div>
              ))}
            </div>

            <div className="hidden overflow-x-auto md:block">
              <table className="min-w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-[#1C201C]/10 bg-[#F8F8F5] text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
                    <th className="px-5 py-3">Capability</th>
                    <th className="px-4 py-3">Benchmark Type</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Measured Result</th>
                    <th className="px-5 py-3">Scope</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1C201C]/8 bg-white">
                  {benchmarkRows.map((row) => (
                    <tr key={row.capability} className="hover:bg-[#F8F8F5]/70">
                      <td className="px-5 py-3 font-medium text-[#1C201C]">
                        {row.capability}
                      </td>
                      <td className="px-4 py-3">
                        <BenchmarkKindBadge kind={row.kind} />
                      </td>
                      <td className="px-4 py-3">
                        <MeasurementStatusBadge status={row.status} />
                      </td>
                      <td className="px-4 py-3 font-medium text-[#1C201C]">
                        {row.result}
                      </td>
                      <td className="px-5 py-3 text-[#6B726B]">{row.scope}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {/* Charts */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            {/* MemoryMesh vs Baseline Vector RAG */}
            <section className="mm-card p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-heading text-sm font-bold text-[#1C201C]">
                    MemoryMesh vs Baseline Vector RAG (%)
                  </h2>
                  <p className="text-xs text-[#6B726B]">
                    Accuracy comparison against standard vector-only retrieval
                  </p>
                </div>

                {liveQa?.executed && (
                  <div className="inline-flex rounded-lg border border-[#1C201C]/12 bg-[#F8F8F5] p-0.5 text-[11px] font-medium">
                    <button
                      type="button"
                      onClick={() => setComparisonView('offline')}
                      className={`rounded-md px-2.5 py-1 ${
                        comparisonView === 'offline'
                          ? 'bg-white text-[#1C201C] shadow-xs'
                          : 'text-[#6B726B]'
                      }`}
                    >
                      Offline (120)
                    </button>
                    <button
                      type="button"
                      onClick={() => setComparisonView('live_gemini')}
                      className={`rounded-md px-2.5 py-1 ${
                        comparisonView === 'live_gemini'
                          ? 'bg-[#625BF6] text-white shadow-xs'
                          : 'text-[#6B726B]'
                      }`}
                    >
                      Live Gemini (10)
                    </button>
                  </div>
                )}
              </div>

              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={comparisonChartData}
                    margin={{ top: 8, right: 12, left: -16, bottom: 0 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(28, 32, 28, 0.08)" vertical={false} />
                    <XAxis
                      dataKey="metric"
                      tick={{ fill: '#4B524B', fontSize: 11 }}
                    />
                    <YAxis domain={[0, 100]} tick={{ fill: '#4B524B', fontSize: 11 }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#FFFFFF',
                        borderColor: 'rgba(28,32,28,0.15)',
                        borderRadius: '0.75rem',
                        fontSize: '12px',
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: '12px' }} />
                    <Bar
                      dataKey="MemoryMesh"
                      name="MemoryMesh"
                      fill="#625BF6"
                      radius={[4, 4, 0, 0]}
                      isAnimationActive={false}
                    />
                    <Bar
                      dataKey="BaselineRAG"
                      name="Baseline Vector RAG"
                      fill="#CBD5E1"
                      radius={[4, 4, 0, 0]}
                      isAnimationActive={false}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>

            {/* Retrieval & Filtering Ablation */}
            {ablationChartData.length > 0 && (
              <section className="mm-card p-5">
                <div className="mb-4">
                  <h2 className="font-heading text-sm font-bold text-[#1C201C]">
                    Retrieval Pipeline Ablation (%)
                  </h2>
                  <p className="text-xs text-[#6B726B]">
                    Accuracy contribution as temporal, context, and conflict filters are added
                  </p>
                </div>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={ablationChartData}
                      margin={{ top: 8, right: 12, left: -16, bottom: 0 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(28, 32, 28, 0.08)" vertical={false} />
                      <XAxis dataKey="step" tick={{ fill: '#4B524B', fontSize: 11 }} />
                      <YAxis domain={[0, 100]} tick={{ fill: '#4B524B', fontSize: 11 }} />
                      <Tooltip
                        formatter={(value, _name, props) => [`${value}%`, props.payload.label]}
                        contentStyle={{
                          backgroundColor: '#FFFFFF',
                          borderColor: 'rgba(28,32,28,0.15)',
                          borderRadius: '0.75rem',
                          fontSize: '12px',
                        }}
                      />
                      <Bar
                        dataKey="accuracy"
                        name="Accuracy (%)"
                        fill="#15803D"
                        radius={[4, 4, 0, 0]}
                        isAnimationActive={false}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </section>
            )}
          </div>

          {/* Expandable Technical Details */}
          <section className="mm-card overflow-hidden">
            <button
              type="button"
              onClick={() => setShowTechnical((v) => !v)}
              aria-expanded={showTechnical}
              className="flex w-full items-center justify-between px-5 py-4 text-left hover:bg-[#F8F8F5]"
            >
              <div>
                <h2 className="font-heading text-sm font-bold text-[#1C201C]">
                  Technical Details &amp; Individual Test Cases
                </h2>
                <p className="text-xs text-[#6B726B]">
                  Confusion matrix, scalability latency, live Gemini test breakdowns, failed cases, and exports
                </p>
              </div>
              {showTechnical ? (
                <ChevronUp className="h-4 w-4 text-[#6B726B]" />
              ) : (
                <ChevronDown className="h-4 w-4 text-[#6B726B]" />
              )}
            </button>

            {showTechnical && (
              <div className="space-y-6 border-t border-[#1C201C]/10 p-5">
                {/* Export & Filters Bar */}
                <div className="flex flex-wrap items-center justify-between gap-3">
                  {p7 ? (
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <select
                        aria-label="Split Filter"
                        value={splitFilter}
                        onChange={(e) => setSplitFilter(e.target.value)}
                        className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-1.5"
                      >
                        <option value="all">All Splits</option>
                        <option value="dev">Dev (60%)</option>
                        <option value="validation">Validation (20%)</option>
                        <option value="held_out">Held-Out Test (20%)</option>
                      </select>
                      <select
                        aria-label="Domain Filter"
                        value={domainFilter}
                        onChange={(e) => setDomainFilter(e.target.value)}
                        className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-1.5"
                      >
                        <option value="all">All Domains</option>
                        {domains.map((dom) => (
                          <option key={dom} value={dom}>
                            {dom.replaceAll('_', ' ')}
                          </option>
                        ))}
                      </select>
                      <select
                        aria-label="Pipeline Filter"
                        value={pipelineFilter}
                        onChange={(e) => setPipelineFilter(e.target.value)}
                        className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-1.5"
                      >
                        <option value="all">All Pipelines</option>
                        <option value="contradiction">Contradiction</option>
                        <option value="decision">Decision Engine</option>
                        <option value="retrieval">Retrieval</option>
                        <option value="answer_qa">Answer QA</option>
                      </select>
                    </div>
                  ) : (
                    <div />
                  )}

                  <div className="flex flex-wrap items-center gap-2">
                    {['json', 'csv', 'markdown'].map((fmt) => (
                      <button
                        key={fmt}
                        type="button"
                        disabled={Boolean(exporting)}
                        onClick={() => handleExport(fmt)}
                        className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-medium disabled:opacity-50"
                      >
                        <Download className="h-3.5 w-3.5 text-[#625BF6]" />
                        {fmt.toUpperCase()}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Confusion Matrix + Scalability */}
                {p7 && (
                  <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
                    {decisionConfusion && (
                      <div className="rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-4">
                        <h3 className="mb-1 font-heading text-sm font-bold text-[#1C201C]">
                          Memory Operation Confusion Matrix ({p7Dec?.dataset_size ?? 220} Cases)
                        </h3>
                        <p className="mb-3 text-xs text-[#6B726B]">
                          Rows = Expected · Columns = Predicted
                        </p>
                        <div className="overflow-x-auto">
                          <table className="min-w-full border-collapse text-center font-mono text-[11px]">
                            <thead>
                              <tr className="border-b border-[#1C201C]/12 text-[#6B726B]">
                                <th className="px-2 py-1.5 text-left">EXP \ PRED</th>
                                {DECISION_OPS.map((op) => (
                                  <th key={op} className="px-1.5 py-1.5">
                                    {op.slice(0, 3)}
                                  </th>
                                ))}
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-[#1C201C]/8 bg-white">
                              {DECISION_OPS.map((expOp) => (
                                <tr key={expOp}>
                                  <td className="px-2 py-1.5 text-left font-bold text-[#1C201C]">
                                    {expOp}
                                  </td>
                                  {DECISION_OPS.map((predOp) => {
                                    const val = decisionConfusion[expOp]?.[predOp] ?? 0;
                                    const isDiag = expOp === predOp;
                                    return (
                                      <td
                                        key={predOp}
                                        className={`px-1.5 py-1.5 ${
                                          val === 0
                                            ? 'text-slate-300'
                                            : isDiag
                                            ? 'bg-emerald-50 font-bold text-emerald-800'
                                            : 'bg-orange-50 font-bold text-[#9F361C]'
                                        }`}
                                      >
                                        {val}
                                      </td>
                                    );
                                  })}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    )}

                    {scalabilityChartData.length > 0 && (
                      <div className="rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-4">
                        <h3 className="mb-1 font-heading text-sm font-bold text-[#1C201C]">
                          Scalability P95 Latency (100 to 2,500 Memories)
                        </h3>
                        <p className="mb-3 text-xs text-[#6B726B]">
                          Milliseconds under increasing corpus size
                        </p>
                        <div className="h-56 w-full">
                          <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={scalabilityChartData}>
                              <CartesianGrid strokeDasharray="3 3" stroke="rgba(28, 32, 28, 0.08)" vertical={false} />
                              <XAxis dataKey="records" tick={{ fill: '#4B524B', fontSize: 11 }} />
                              <YAxis tick={{ fill: '#4B524B', fontSize: 11 }} />
                              <Tooltip />
                              <Legend wrapperStyle={{ fontSize: '12px' }} />
                              <Bar
                                dataKey="RetrievalP95"
                                name="Retrieval P95 (ms)"
                                fill="#625BF6"
                                radius={[4, 4, 0, 0]}
                                isAnimationActive={false}
                              />
                              <Bar
                                dataKey="SemanticP95"
                                name="Semantic Search P95 (ms)"
                                fill="#E76F51"
                                radius={[4, 4, 0, 0]}
                                isAnimationActive={false}
                              />
                            </BarChart>
                          </ResponsiveContainer>
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {/* Individual Live Gemini QA Cases */}
                {liveQa?.per_case_details?.length > 0 && (
                  <div className="space-y-2">
                    <h3 className="font-heading text-sm font-bold text-[#1C201C]">
                      Live Gemini Held-Out Test Cases ({liveQa.per_case_details.length})
                    </h3>
                    <div className="overflow-x-auto rounded-xl border border-[#1C201C]/10">
                      <table className="min-w-full border-collapse text-left text-xs">
                        <thead>
                          <tr className="border-b border-[#1C201C]/10 bg-[#F8F8F5] text-[11px] uppercase text-[#6B726B]">
                            <th className="px-3 py-2">Query ID</th>
                            <th className="px-3 py-2">Category</th>
                            <th className="px-3 py-2">MemoryMesh</th>
                            <th className="px-3 py-2">Baseline RAG</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#1C201C]/8 bg-white">
                          {liveQa.per_case_details.map((item) => (
                            <tr key={item.question_id}>
                              <td className="px-3 py-2 font-mono font-semibold text-[#625BF6]">
                                {item.question_id}
                              </td>
                              <td className="px-3 py-2 text-[#4B524B]">
                                {String(item.category).replace(/_/g, ' ')}
                              </td>
                              <td className="px-3 py-2">
                                <span
                                  className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                                    item.memorymesh_factual_ok
                                      ? 'bg-emerald-50 text-emerald-800'
                                      : 'bg-orange-50 text-[#9F361C]'
                                  }`}
                                >
                                  {item.memorymesh_factual_ok ? 'PASS' : 'FAIL'}
                                </span>
                              </td>
                              <td className="px-3 py-2">
                                <span
                                  className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                                    item.baseline_factual_ok
                                      ? 'bg-emerald-50 text-emerald-800'
                                      : 'bg-orange-50 text-[#9F361C]'
                                  }`}
                                >
                                  {item.baseline_factual_ok ? 'PASS' : 'FAIL'}
                                </span>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

                {/* Failed Case Inspector */}
                {p7 && (
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <h3 className="font-heading text-sm font-bold text-[#1C201C]">
                        Discrepancy / Failed Case Inspector ({filteredFailures.length})
                      </h3>
                      <span className="text-xs text-[#6B726B]">
                        Total logged: {p7.failed_cases_summary?.total_failed ?? 0}
                      </span>
                    </div>
                    {filteredFailures.length === 0 ? (
                      <p className="rounded-xl bg-emerald-50 px-4 py-3 text-xs font-medium text-emerald-800">
                        No failed cases match the active filter.
                      </p>
                    ) : (
                      <div className="overflow-x-auto rounded-xl border border-[#1C201C]/10">
                        <table className="min-w-full border-collapse text-left text-xs">
                          <thead>
                            <tr className="border-b border-[#1C201C]/10 bg-[#F8F8F5] text-[11px] uppercase text-[#6B726B]">
                              <th className="px-3 py-2">Case ID</th>
                              <th className="px-3 py-2">Pipeline</th>
                              <th className="px-3 py-2">Split</th>
                              <th className="px-3 py-2">Expected</th>
                              <th className="px-3 py-2">Predicted</th>
                              <th className="px-3 py-2">Cause</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[#1C201C]/8 bg-white">
                            {filteredFailures.slice(0, 40).map((f) => (
                              <tr key={`${f.pipeline}-${f.case_id}`}>
                                <td className="px-3 py-2 font-mono font-semibold text-[#9F361C]">
                                  {f.case_id}
                                </td>
                                <td className="px-3 py-2">{f.pipeline}</td>
                                <td className="px-3 py-2 text-[#6B726B]">{f.split}</td>
                                <td className="px-3 py-2 font-medium">{f.expected}</td>
                                <td className="px-3 py-2">{f.predicted}</td>
                                <td className="px-3 py-2 text-[#4B524B]">{f.identified_cause}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                )}

                {/* Quick Run Verification Cases */}
                {p5cases.length > 0 && (
                  <div className="space-y-2">
                    <h3 className="font-heading text-sm font-bold text-[#1C201C]">
                      Quick Suite Test Cases ({p5cases.length})
                    </h3>
                    <div className="overflow-x-auto rounded-xl border border-[#1C201C]/10">
                      <table className="min-w-full border-collapse text-left text-xs">
                        <thead>
                          <tr className="border-b border-[#1C201C]/10 bg-[#F8F8F5] text-[11px] uppercase text-[#6B726B]">
                            <th className="px-3 py-2">Case ID</th>
                            <th className="px-3 py-2">Category</th>
                            <th className="px-3 py-2">Question</th>
                            <th className="px-3 py-2">MemoryMesh</th>
                            <th className="px-3 py-2">Baseline RAG</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#1C201C]/8 bg-white">
                          {p5cases.map((c) => (
                            <tr key={c.id}>
                              <td className="px-3 py-2 font-mono font-semibold text-[#625BF6]">{c.id}</td>
                              <td className="px-3 py-2">{c.category}</td>
                              <td className="px-3 py-2">{c.question}</td>
                              <td className="px-3 py-2">
                                <span
                                  className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                                    c.memorymesh_passed
                                      ? 'bg-emerald-50 text-emerald-800'
                                      : 'bg-orange-50 text-[#9F361C]'
                                  }`}
                                >
                                  {c.memorymesh_passed ? 'PASS' : 'FAIL'}
                                </span>
                              </td>
                              <td className="px-3 py-2">
                                <span
                                  className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                                    c.baseline_passed
                                      ? 'bg-emerald-50 text-emerald-800'
                                      : 'bg-orange-50 text-[#9F361C]'
                                  }`}
                                >
                                  {c.baseline_passed ? 'PASS' : 'FAIL'}
                                </span>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

                <div className="space-y-1 rounded-xl bg-[#F8F8F5] p-4 text-xs text-[#4B524B]">
                  <p className="font-heading font-bold text-[#1C201C]">Methodology</p>
                  <p>{data?.methodology?.phase4_source}</p>
                  <p>{data?.methodology?.phase5_source}</p>
                  <p>{data?.methodology?.note}</p>
                </div>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
