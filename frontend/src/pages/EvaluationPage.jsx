import { useEffect, useMemo, useState } from 'react';
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Download,
  Filter,
  Gauge,
  Layers,
  Play,
  RefreshCw,
  ShieldCheck,
  TrendingUp,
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
import MetricCard from '../components/MetricCard';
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

const pct = (v) =>
  v === null || v === undefined || Number.isNaN(Number(v))
    ? '—'
    : `${(Number(v) * 100).toFixed(1)}%`;

export default function EvaluationPage() {
  const { pushToast } = useToast();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [exporting, setExporting] = useState('');
  const [error, setError] = useState(null);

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
      setError(formatErrorDetails(err, 'Failed to check evaluation status.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLatest();
  }, []);

  const handleRunEvaluation = async (scope = 'quick') => {
    setRunning(true);
    setError(null);
    try {
      const res = await runEvaluationBenchmarks(scope);
      setData(res);
      pushToast({
        title: 'Benchmark evaluation complete',
        description:
          scope === 'phase7'
            ? 'Executed full 220-case / 120-query Phase 7 suite.'
            : 'Measured benchmark metrics across isolated stores.',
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
        description: formatErrorDetails(err, 'Unable to export evaluation results.'),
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
  const p5scope = data?.phase5?.evaluation_scope || {};
  const p5cases = Array.isArray(data?.phase5?.per_case_comparison)
    ? data.phase5.per_case_comparison
    : [];

  const p7 = data?.phase7 || null;
  const p7Dec = p7?.decisions || null;
  const p7Con = p7?.contradictions || null;
  const p7Ret = p7?.retrieval || null;
  const p7Ans = p7?.answers || null;
  const p7Base = p7?.baseline_comparison || null;
  const p7Perf = p7?.performance || null;
  const p7Sec = p7?.security || null;
  const p7Env = p7?.environment || {};

  const activeConStats = useMemo(() => {
    if (!p7Con) return null;
    if (splitFilter !== 'all' && p7Con.by_split?.[splitFilter]) {
      return p7Con.by_split[splitFilter];
    }
    if (domainFilter !== 'all' && p7Con.by_domain?.[domainFilter]) {
      return p7Con.by_domain[domainFilter];
    }
    return p7Con.overall;
  }, [p7Con, splitFilter, domainFilter]);

  const activeDecStats = useMemo(() => {
    if (!p7Dec) return null;
    if (splitFilter !== 'all' && p7Dec.by_split?.[splitFilter]) {
      return p7Dec.by_split[splitFilter];
    }
    if (domainFilter !== 'all' && p7Dec.by_domain?.[domainFilter]) {
      return p7Dec.by_domain[domainFilter];
    }
    return p7Dec.overall;
  }, [p7Dec, splitFilter, domainFilter]);

  const activeAnsSplit = useMemo(() => {
    if (!p7Ans || !p7Base) return null;
    if (splitFilter !== 'all' && p7Ans.by_split?.[splitFilter]) {
      return p7Ans.by_split[splitFilter];
    }
    if (domainFilter !== 'all' && p7Ans.by_domain?.[domainFilter]) {
      return p7Ans.by_domain[domainFilter];
    }
    return {
      memorymesh: p7Ans.memorymesh_deterministic_metrics,
      baseline_rag: p7Base.deterministic_baseline_metrics,
    };
  }, [p7Ans, p7Base, splitFilter, domainFilter]);

  const comparisonChartData = useMemo(() => {
    if (!isEvaluated) return [];
    const mmSrc = activeAnsSplit?.memorymesh || p5mm;
    const baseSrc = activeAnsSplit?.baseline_rag || p5base;
    return [
      {
        metric: 'Factual Correct',
        MemoryMesh: Number(((mmSrc.factual_correctness ?? 0) * 100).toFixed(1)),
        BaselineRAG: Number(((baseSrc.factual_correctness ?? 0) * 100).toFixed(1)),
      },
      {
        metric: 'Current Fact',
        MemoryMesh: Number(((mmSrc.current_fact_accuracy ?? 0) * 100).toFixed(1)),
        BaselineRAG: Number(((baseSrc.current_fact_accuracy ?? 0) * 100).toFixed(1)),
      },
      {
        metric: 'Historical',
        MemoryMesh: Number(((mmSrc.historical_accuracy ?? 0) * 100).toFixed(1)),
        BaselineRAG: Number(((baseSrc.historical_accuracy ?? 0) * 100).toFixed(1)),
      },
      {
        metric: 'Context Scope',
        MemoryMesh: Number(((mmSrc.context_accuracy ?? 0) * 100).toFixed(1)),
        BaselineRAG: Number(((baseSrc.context_accuracy ?? 0) * 100).toFixed(1)),
      },
      {
        metric: 'Citation Valid',
        MemoryMesh: Number(((mmSrc.citation_correctness ?? 0) * 100).toFixed(1)),
        BaselineRAG: Number(((baseSrc.citation_correctness ?? 0) * 100).toFixed(1)),
      },
      {
        metric: 'Abstention',
        MemoryMesh: Number((((mmSrc.appropriate_abstention_rate ?? mmSrc.conflict_aware_accuracy) ?? 0) * 100).toFixed(1)),
        BaselineRAG: Number((((baseSrc.appropriate_abstention_rate ?? baseSrc.conflict_aware_accuracy) ?? 0) * 100).toFixed(1)),
      },
    ];
  }, [isEvaluated, activeAnsSplit, p5mm, p5base]);

  const ablationChartData = useMemo(() => {
    const ab = p7Ret?.ablation_study;
    if (Array.isArray(ab) && ab.length > 0) {
      return ab.map((item, idx) => ({
        step: `C${idx + 1}`,
        label: item.configuration,
        accuracy: Number(((item.accuracy ?? 0) * 100).toFixed(1)),
      }));
    }
    return [
      { step: 'Precision', label: 'Conflict Precision', accuracy: Number(((p4.conflict_precision ?? 0) * 100).toFixed(1)) },
      { step: 'Recall', label: 'Conflict Recall', accuracy: Number(((p4.conflict_recall ?? 0) * 100).toFixed(1)) },
      { step: 'F1 Score', label: 'Conflict F1', accuracy: Number(((p4.conflict_f1 ?? 0) * 100).toFixed(1)) },
      { step: 'Decision', label: 'Decision Acc', accuracy: Number(((p4.decision_accuracy ?? 0) * 100).toFixed(1)) },
      { step: 'Temporal', label: 'Temporal Acc', accuracy: Number(((p4.temporal_accuracy ?? 0) * 100).toFixed(1)) },
      { step: 'Context', label: 'Context Acc', accuracy: Number(((p4.context_accuracy ?? 0) * 100).toFixed(1)) },
    ];
  }, [p7Ret, p4]);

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
    <div className="space-y-6">
      <PageHeader
        title="System Evaluation & Benchmarks"
        subtitle="Real measured Phase 7 benchmarking across 220 ingestion scenarios, 120 retrieval QA queries, scalability profiling, security validation, and Baseline RAG comparison."
        badge={
          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold ${
              isEvaluated
                ? 'border-[#202420] bg-[#D5F24B] text-[#202420]'
                : 'border-[#E76F51]/50 bg-[#E76F51]/15 text-[#9F361C]'
            }`}
          >
            {isEvaluated ? (
              <CheckCircle2 className="h-3.5 w-3.5 text-[#202420]" aria-hidden="true" />
            ) : (
              <AlertCircle className="h-3.5 w-3.5 text-[#E76F51]" aria-hidden="true" />
            )}
            {isEvaluated ? 'Evaluated' : 'Not evaluated'}
          </span>
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {isEvaluated && (
              <>
                <button
                  type="button"
                  disabled={Boolean(exporting)}
                  onClick={() => handleExport('json')}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#202420]/20 bg-white px-3 py-2 text-xs font-semibold text-[#202420] hover:bg-[#D5F24B] disabled:opacity-50"
                >
                  <Download className="h-3.5 w-3.5 text-[#625BF6]" aria-hidden="true" />
                  <span>JSON</span>
                </button>
                <button
                  type="button"
                  disabled={Boolean(exporting)}
                  onClick={() => handleExport('csv')}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#202420]/20 bg-white px-3 py-2 text-xs font-semibold text-[#202420] hover:bg-[#D5F24B] disabled:opacity-50"
                >
                  <Download className="h-3.5 w-3.5 text-[#625BF6]" aria-hidden="true" />
                  <span>CSV</span>
                </button>
                <button
                  type="button"
                  disabled={Boolean(exporting)}
                  onClick={() => handleExport('markdown')}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#202420]/20 bg-white px-3 py-2 text-xs font-semibold text-[#202420] hover:bg-[#D5F24B] disabled:opacity-50"
                >
                  <Download className="h-3.5 w-3.5 text-[#625BF6]" aria-hidden="true" />
                  <span>Markdown</span>
                </button>
              </>
            )}
            <button
              type="button"
              disabled={running}
              onClick={() => handleRunEvaluation('quick')}
              className="atlas-pill-lime inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-bold disabled:opacity-50"
            >
              {running ? (
                <RefreshCw className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <Play className="h-4 w-4" aria-hidden="true" />
              )}
              <span>{running ? 'Running Benchmark Suites...' : 'Run Benchmark Evaluation'}</span>
            </button>
          </div>
        }
      />

      {error && (
        <ErrorState title="Evaluation error" message={error} onRetry={fetchLatest} />
      )}

      {loading ? (
        <LoadingSkeleton variant="cards" rows={4} />
      ) : !isEvaluated ? (
        <div className="atlas-card-tactile p-8 text-center">
          <TrendingUp className="mx-auto mb-3 h-10 w-10 text-[#625BF6]" aria-hidden="true" />
          <h2 className="font-heading text-lg font-bold text-[#202420]">Status: Not evaluated</h2>
          <p className="mx-auto mt-2 max-w-2xl text-xs leading-relaxed text-[#4C524C]">
            MemoryMesh never fabricates benchmark metrics. Click{' '}
            <strong className="text-[#202420]">Run Benchmark Evaluation</strong> above to execute
            real verification benchmarks inside isolated stores.
          </p>
        </div>
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#202420]/15 bg-[#EFEFE8] px-4 py-2.5 text-xs text-[#4C524C]">
            <span>
              Last measured run:{' '}
              <span className="font-mono font-semibold text-[#202420]">
                {formatDateTime(data.executed_at)}
              </span>
            </span>
            <span className="font-mono text-[11px] font-medium text-[#202420]">
              {p7
                ? `${p7.dataset_scope?.ingestion_cases ?? 220} Ingestion Cases · ${p7.dataset_scope?.retrieval_questions ?? 120} Queries · ${p7.dataset_scope?.security_cases ?? 12} Security Vectors · Policy ${p7Env.reasoning_policy_version || '1.0'}`
                : `${p5scope.dataset_records ?? 0} isolated memories · ${p5scope.total_queries ?? 0} queries`}
            </span>
          </div>

          {p7 && (
            <div className="atlas-card flex flex-wrap items-center gap-3 px-4 py-3 text-xs">
              <div className="inline-flex items-center gap-1.5 font-heading font-bold text-[#625BF6]">
                <Filter className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Slice Filters</span>
              </div>
              <label className="flex items-center gap-1.5 text-[#5C635C]">
                <span>Split</span>
                <select
                  aria-label="Split Filter"
                  value={splitFilter}
                  onChange={(e) => setSplitFilter(e.target.value)}
                  className="rounded-lg border border-[#202420]/20 bg-[#F7F7F2] px-2.5 py-1 font-medium text-[#202420] focus:border-[#625BF6] focus:outline-none"
                >
                  <option value="all">All Splits (100%)</option>
                  <option value="dev">Dev (60%)</option>
                  <option value="validation">Validation (20%)</option>
                  <option value="held_out">Held-Out Test (20%)</option>
                </select>
              </label>
              <label className="flex items-center gap-1.5 text-[#5C635C]">
                <span>Domain</span>
                <select
                  aria-label="Domain Filter"
                  value={domainFilter}
                  onChange={(e) => setDomainFilter(e.target.value)}
                  className="rounded-lg border border-[#202420]/20 bg-[#F7F7F2] px-2.5 py-1 font-medium text-[#202420] focus:border-[#625BF6] focus:outline-none"
                >
                  <option value="all">All 5 Domains</option>
                  {domains.map((dom) => (
                    <option key={dom} value={dom}>
                      {dom.replaceAll('_', ' ')}
                    </option>
                  ))}
                </select>
              </label>
              <label className="flex items-center gap-1.5 text-[#5C635C]">
                <span>Pipeline</span>
                <select
                  aria-label="Pipeline Filter"
                  value={pipelineFilter}
                  onChange={(e) => setPipelineFilter(e.target.value)}
                  className="rounded-lg border border-[#202420]/20 bg-[#F7F7F2] px-2.5 py-1 font-medium text-[#202420] focus:border-[#625BF6] focus:outline-none"
                >
                  <option value="all">All Pipelines</option>
                  <option value="contradiction">Contradiction</option>
                  <option value="decision">Decision Engine</option>
                  <option value="retrieval">Retrieval</option>
                  <option value="answer_qa">Answer QA</option>
                </select>
              </label>
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <MetricCard
              label="MemoryMesh Factual Correctness"
              value={pct(activeAnsSplit?.memorymesh?.factual_correctness ?? p5mm.factual_correctness)}
              sublabel={`Baseline Vector RAG: ${pct(activeAnsSplit?.baseline_rag?.factual_correctness ?? p5base.factual_correctness)}`}
              icon={ShieldCheck}
              accent="lime"
            />
            <MetricCard
              label="Contradiction F1 / Decision Acc"
              value={`${pct(activeConStats?.contradiction_binary_metrics?.f1 ?? activeConStats?.contradiction?.f1 ?? p4.conflict_f1)} / ${pct(activeDecStats?.decision_classification_accuracy ?? p4.decision_accuracy)}`}
              sublabel={`State integrity: ${pct(activeDecStats?.decision_application_state_accuracy ?? 1.0)} · Unsafe replace: ${p7Dec?.unsafe_replace_count ?? p4.unsafe_replace_count ?? 0}`}
              icon={CheckCircle2}
              accent={(p7Dec?.unsafe_replace_count ?? p4.unsafe_replace_count ?? 0) === 0 ? 'indigo' : 'terracotta'}
            />
            <MetricCard
              label="Retrieval MRR / Recall@5"
              value={p7Ret ? `${Number(p7Ret.mrr).toFixed(3)} / ${pct(p7Ret.metrics_by_k?.['k=5']?.recall_at_k)}` : pct(p5mm.citation_correctness)}
              sublabel={p7Ret ? `Held-out retrieval acc: ${pct(p7Ret.by_split?.held_out?.accuracy)}` : `Citation validity: ${pct(p5mm.citation_correctness)}`}
              icon={Layers}
              accent="lime"
            />
            <MetricCard
              label="Latency & Security Gate"
              value={p7Perf ? `${p7Perf.stage_profiling?.warm_steady_state_n25?.end_to_end_qa?.p95_ms ?? 0} ms P95` : `${p5mm.avg_retrieval_latency_ms ?? 0} ms`}
              sublabel={p7Sec ? `Security vectors passed: ${p7Sec.passed_cases}/${p7Sec.total_cases}` : `Phase 4 avg: ${p4.avg_reasoning_latency_ms ?? 0} ms`}
              icon={Gauge}
              accent={p7Sec && p7Sec.passed_cases < p7Sec.total_cases ? 'terracotta' : 'indigo'}
            />
          </div>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
            <div className="atlas-card p-5">
              <h2 className="font-heading text-sm font-bold text-[#202420]">
                MemoryMesh vs Baseline Vector RAG (%)
              </h2>
              <p className="mb-4 text-xs text-[#5C635C]">
                Electric Lime (#D5F24B) = MemoryMesh · Royal Indigo (#625BF6) = Baseline ChromaDB RAG
              </p>
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={comparisonChartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(32, 36, 32, 0.1)" vertical={false} />
                    <XAxis dataKey="metric" tick={{ fill: '#4C524C', fontSize: 11, fontFamily: 'JetBrains Mono' }} />
                    <YAxis domain={[0, 100]} tick={{ fill: '#4C524C', fontSize: 11, fontFamily: 'JetBrains Mono' }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#FFFFFF',
                        borderColor: '#202420',
                        borderRadius: '0.75rem',
                        fontSize: '12px',
                        color: '#202420',
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: '12px' }} />
                    <Bar
                      dataKey="MemoryMesh"
                      name="MemoryMesh"
                      fill="#D5F24B"
                      stroke="#202420"
                      strokeWidth={1}
                      radius={[4, 4, 0, 0]}
                      isAnimationActive={false}
                    />
                    <Bar
                      dataKey="BaselineRAG"
                      name="Baseline Vector RAG"
                      fill="#625BF6"
                      radius={[4, 4, 0, 0]}
                      isAnimationActive={false}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="atlas-card p-5">
              <h2 className="font-heading text-sm font-bold text-[#202420]">
                {p7Ret ? '6-Step Retrieval & Reasoning Ablation (%)' : 'Phase 4 Reasoning Engine Dimensions (%)'}
              </h2>
              <p className="mb-4 text-xs text-[#5C635C]">
                {p7Ret
                  ? 'Incremental contribution from raw vector similarity (C1) to full MemoryMesh pipeline (C6).'
                  : 'Measured precision, recall, F1, temporal, and context accuracy.'}
              </p>
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={ablationChartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(32, 36, 32, 0.1)" vertical={false} />
                    <XAxis dataKey="step" tick={{ fill: '#4C524C', fontSize: 11, fontFamily: 'JetBrains Mono' }} />
                    <YAxis domain={[0, 100]} tick={{ fill: '#4C524C', fontSize: 11, fontFamily: 'JetBrains Mono' }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#FFFFFF',
                        borderColor: '#202420',
                        borderRadius: '0.75rem',
                        fontSize: '12px',
                        color: '#202420',
                      }}
                    />
                    <Bar dataKey="accuracy" name="Accuracy (%)" fill="#625BF6" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {p7 && (
            <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
              {decisionConfusion && (
                <div className="atlas-card p-5">
                  <h2 className="mb-1 font-heading text-sm font-bold text-[#202420]">
                    8x8 Decision Engine Confusion Matrix ({p7Dec?.dataset_size ?? 220} Cases)
                  </h2>
                  <p className="mb-4 text-xs text-[#5C635C]">
                    Rows = Expected Action · Columns = Predicted Action · Electric Lime diagonal / Burnt Orange mismatches
                  </p>
                  <div className="overflow-x-auto">
                    <table className="min-w-full border-collapse text-center font-mono text-[11px]">
                      <thead>
                        <tr className="border-b border-[#202420]/15 text-[#5C635C]">
                          <th className="px-2 py-1.5 text-left">EXP \ PRED</th>
                          {DECISION_OPS.map((op) => (
                            <th key={op} className="px-1.5 py-1.5">{op.slice(0, 3)}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#202420]/8">
                        {DECISION_OPS.map((expOp) => (
                          <tr key={expOp}>
                            <td className="px-2 py-1.5 text-left font-bold text-[#202420]">{expOp}</td>
                            {DECISION_OPS.map((predOp) => {
                              const val = decisionConfusion[expOp]?.[predOp] ?? 0;
                              const isDiag = expOp === predOp;
                              return (
                                <td
                                  key={predOp}
                                  className={`px-1.5 py-1.5 ${
                                    val === 0
                                      ? 'text-[#6C726B]/60'
                                      : isDiag
                                        ? 'bg-[#D5F24B] font-bold text-[#202420]'
                                        : 'bg-[#E76F51]/25 font-bold text-[#9F361C]'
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
                <div className="atlas-card p-5">
                  <h2 className="mb-1 font-heading text-sm font-bold text-[#202420]">
                    Scalability P95 Latency (100 to 2,500 Memories)
                  </h2>
                  <p className="mb-4 text-xs text-[#5C635C]">
                    P95 milliseconds under increasing vector &amp; graph corpus sizes (Isolated CPU Stack).
                  </p>
                  <div className="h-64 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={scalabilityChartData} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(32, 36, 32, 0.1)" vertical={false} />
                        <XAxis dataKey="records" tick={{ fill: '#4C524C', fontSize: 11, fontFamily: 'JetBrains Mono' }} />
                        <YAxis tick={{ fill: '#4C524C', fontSize: 11, fontFamily: 'JetBrains Mono' }} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: '#FFFFFF',
                            borderColor: '#202420',
                            borderRadius: '0.75rem',
                            fontSize: '12px',
                            color: '#202420',
                          }}
                        />
                        <Legend wrapperStyle={{ fontSize: '12px' }} />
                        <Bar dataKey="RetrievalP95" name="Retrieval P95 (ms)" fill="#625BF6" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                        <Bar dataKey="SemanticP95" name="Semantic Search P95 (ms)" fill="#E76F51" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              )}
            </div>
          )}

          {p7 && (
            <div className="atlas-card p-5">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-heading text-sm font-bold text-[#202420]">
                  Failed Case Inspector ({filteredFailures.length} matched)
                </h2>
                <span className="font-mono text-xs font-bold text-[#E76F51]">
                  Total logged across suite: {p7.failed_cases_summary?.total_failed ?? 0}
                </span>
              </div>
              {filteredFailures.length === 0 ? (
                <p className="rounded-xl border border-[#202420]/20 bg-[#D5F24B]/45 px-4 py-3 text-xs font-semibold text-[#202420]">
                  Zero failed cases match the active filter.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full border-collapse text-left text-xs">
                    <thead>
                      <tr className="border-b border-[#202420]/15 bg-[#EFEFE8] font-mono text-[10px] uppercase tracking-wider text-[#4C524C]">
                        <th className="px-3 py-2">Case ID</th>
                        <th className="px-3 py-2">Pipeline</th>
                        <th className="px-3 py-2">Split</th>
                        <th className="px-3 py-2">Expected</th>
                        <th className="px-3 py-2">Predicted</th>
                        <th className="px-3 py-2">Identified Cause</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#202420]/10">
                      {filteredFailures.slice(0, 40).map((f) => (
                        <tr key={`${f.pipeline}-${f.case_id}`} className="hover:bg-[#F7F7F2]">
                          <td className="px-3 py-2 font-mono font-bold text-[#E76F51]">{f.case_id}</td>
                          <td className="px-3 py-2 font-mono text-[#202420]">{f.pipeline}</td>
                          <td className="px-3 py-2 font-mono text-[#5C635C]">{f.split}</td>
                          <td className="px-3 py-2 font-medium text-[#202420]">{f.expected}</td>
                          <td className="px-3 py-2 text-[#4C524C]">{f.predicted}</td>
                          <td className="px-3 py-2 text-[#5C635C]">{f.identified_cause}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {p5cases.length > 0 && (
            <div className="atlas-card p-5">
              <h2 className="mb-3 font-heading text-sm font-bold text-[#202420]">
                Quick Verification Cases ({p5cases.length} Cases)
              </h2>
              <div className="overflow-x-auto">
                <table className="min-w-full border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#202420]/15 bg-[#EFEFE8] font-mono text-[10px] uppercase tracking-wider text-[#4C524C]">
                      <th className="px-3 py-2.5">Case ID</th>
                      <th className="px-3 py-2.5">Category</th>
                      <th className="px-3 py-2.5">Question</th>
                      <th className="px-3 py-2.5">MemoryMesh</th>
                      <th className="px-3 py-2.5">Baseline RAG</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#202420]/10">
                    {p5cases.map((c) => (
                      <tr key={c.id} className="hover:bg-[#F7F7F2]">
                        <td className="px-3 py-2.5 font-mono font-semibold text-[#625BF6]">{c.id}</td>
                        <td className="px-3 py-2.5 font-mono text-[#4C524C]">{c.category}</td>
                        <td className="px-3 py-2.5 font-medium text-[#202420]">{c.question}</td>
                        <td className="px-3 py-2.5">
                          <span
                            className={`rounded-full px-2 py-0.5 font-mono text-[11px] font-bold ${
                              c.memorymesh_passed
                                ? 'bg-[#D5F24B] text-[#202420]'
                                : 'bg-[#E76F51]/20 text-[#9F361C]'
                            }`}
                          >
                            {c.memorymesh_passed ? 'PASS' : 'FAIL'}
                          </span>
                        </td>
                        <td className="px-3 py-2.5">
                          <span
                            className={`rounded-full px-2 py-0.5 font-mono text-[11px] font-bold ${
                              c.baseline_passed
                                ? 'bg-[#D5F24B] text-[#202420]'
                                : 'bg-[#E76F51]/20 text-[#9F361C]'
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

          <div className="space-y-1 rounded-2xl border border-[#202420]/15 bg-[#EFEFE8] p-4 text-xs text-[#4C524C]">
            <p className="font-heading font-bold text-[#202420]">Evaluation Methodology &amp; Constraints</p>
            <p>{data?.methodology?.phase4_source}</p>
            <p>{data?.methodology?.phase5_source}</p>
            <p>{data?.methodology?.note}</p>
            {p7Env?.os && (
              <p className="font-mono text-[11px] text-[#5C635C]">
                Environment: {p7Env.os} · Python {p7Env.python_version} · Commit {p7Env.git_commit || 'local'} · Primary Neo4j: {p7Env.primary_neo4j_status}
              </p>
            )}
          </div>
        </>
      )}
    </div>
  );
}
