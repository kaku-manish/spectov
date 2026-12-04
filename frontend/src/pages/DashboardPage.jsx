import { Link } from 'react-router-dom';
import {
  Activity,
  Archive,
  ArrowRight,
  BookOpenCheck,
  Clock,
  Cpu,
  Database,
  FileCheck2,
  Gauge,
  GitBranch,
  History,
  Layers,
  PlusCircle,
  RefreshCw,
  Server,
  Share2,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import BrandLogo from '../components/BrandLogo';
import MemoryStatusBadge from '../components/MemoryStatusBadge';
import MetricCard from '../components/MetricCard';
import Phase4DashboardSection from '../components/Phase4DashboardSection';
import Phase5DashboardSection from '../components/Phase5DashboardSection';
import StatusBadge from '../components/StatusBadge';
import {
  Bar,
  BarChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  SERVICE_STATUS,
  formatDateTime,
  formatLatency,
  formatTimestamp,
} from '../utils/formatters';

const SERVICE_ICONS = {
  backend: Server,
  gemini: Cpu,
  neo4j: Share2,
  chromadb: Database,
  embeddings: Layers,
};

function deriveInitializationStatus(services, isChecking) {
  const backendStatus = services?.backend?.status;
  const chromaStatus = services?.chromadb?.status;

  if (isChecking && backendStatus === SERVICE_STATUS.CHECKING) {
    return {
      label: 'Checking...',
      detail: 'Querying FastAPI health endpoint',
      tone: 'text-cyan-300',
    };
  }
  if (backendStatus === SERVICE_STATUS.CONNECTED && chromaStatus === SERVICE_STATUS.CONNECTED) {
    return {
      label: 'Initialized',
      detail: 'Backend, extraction engines & vector store ready',
      tone: 'text-emerald-400',
    };
  }
  if (backendStatus === SERVICE_STATUS.CONNECTED) {
    return {
      label: 'Partially Initialized',
      detail: 'Backend online; inspect System Status for storage details',
      tone: 'text-amber-400',
    };
  }
  return {
    label: 'Backend Offline',
    detail: 'Start FastAPI server to verify environment initialization',
    tone: 'text-rose-400',
  };
}

export default function DashboardPage({ systemState }) {
  const { services, health, dashboard, isChecking, refreshAll } = systemState;
  const initSummary = deriveInitializationStatus(services, isChecking);
  const counts = dashboard?.counts || {};
  const recentActivity = dashboard?.recent_activity || [];
  const analysisMetrics = dashboard?.analysis_metrics || {};
  const indexingSummary = dashboard?.indexing_summary || {};
  const recentAnalyses = analysisMetrics.recent_analyses || [];

  const orderedServices = [
    services.backend,
    services.gemini,
    services.neo4j,
    services.chromadb,
    services.embeddings,
  ].filter(Boolean);

  const appVersion = health?.version ? `v${health.version}` : 'Unavailable';
  const currentPhase =
    health?.phase ||
    'Phase 8 — Deployment & Hackathon Submission';

  return (
    <div className="space-y-8">
      {/* Hero Overview */}
      <section className="relative overflow-hidden rounded-2xl border border-slate-800/80 bg-gradient-to-br from-[#0c1427] via-[#0b1120] to-[#0a0f1d] p-6 sm:p-8">
        <div className="pointer-events-none absolute -top-24 -right-24 h-64 w-64 rounded-full bg-cyan-500/10 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 left-1/3 h-64 w-64 rounded-full bg-purple-500/10 blur-3xl" />

        <div className="relative flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-3">
            <div className="inline-flex items-center gap-2 rounded-full border border-cyan-500/25 bg-cyan-500/10 px-3 py-1 text-xs font-medium text-cyan-300">
              <span className="h-1.5 w-1.5 rounded-full bg-cyan-400" />
              Problem Statement ID: SNH-AI-03
            </div>

            <BrandLogo size="lg" />

            <p className="max-w-2xl text-sm leading-relaxed text-slate-300 sm:text-base">
              Conflict-Aware Long-Term AI Memory — Gemini natural-language fact extraction,
              entity resolution, SentenceTransformer semantic matching, and authoritative
              Neo4j graph persistence.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={refreshAll}
              disabled={isChecking}
              className="inline-flex items-center gap-2 rounded-xl border border-slate-700/80 bg-slate-900/90 px-4 py-2.5 text-sm font-medium text-slate-100 transition hover:border-cyan-500/40 hover:text-cyan-300 disabled:cursor-not-allowed disabled:opacity-60"
            >
              <RefreshCw
                className={`h-4 w-4 ${isChecking ? 'animate-spin' : ''}`}
                aria-hidden="true"
              />
              Refresh
            </button>

            <Link
              to="/demo"
              className="inline-flex items-center gap-2 rounded-xl border border-cyan-500/40 bg-cyan-500/15 px-4 py-2.5 text-sm font-medium text-cyan-200 transition hover:bg-cyan-500/25"
            >
              <Sparkles className="h-4 w-4" aria-hidden="true" />
              Live Demo Lab
            </Link>

            <Link
              to="/add-memory"
              className="inline-flex items-center gap-2 rounded-xl border border-slate-700/80 bg-slate-900/90 px-4 py-2.5 text-sm font-medium text-slate-200 transition hover:border-cyan-500/40 hover:text-cyan-300"
            >
              <PlusCircle className="h-4 w-4" aria-hidden="true" />
              Analyze & Add Memory
            </Link>

            <Link
              to="/graph"
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-2.5 text-sm font-medium text-white shadow-lg shadow-cyan-500/15 transition hover:from-cyan-400 hover:to-blue-500"
            >
              <Share2 className="h-4 w-4" aria-hidden="true" />
              Memory Graph
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </div>

        <div className="relative mt-6 grid grid-cols-1 gap-4 border-t border-slate-800/80 pt-6 sm:grid-cols-3">
          <div className="rounded-xl border border-[#253247] bg-[#080f1e]/80 p-4">
            <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
              Application Version
            </p>
            <p className="mt-1.5 font-mono text-lg font-semibold text-white">
              {appVersion}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Environment: {health?.environment || 'Unknown (Backend offline)'}
            </p>
          </div>

          <div className="rounded-xl border border-[#253247] bg-[#080f1e]/80 p-4">
            <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
              Current Platform Stage
            </p>
            <p className="mt-1.5 text-sm font-semibold text-cyan-300">
              {currentPhase}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Conflict-Aware Graph Memory, Evidence-Based QA, Live Demo Lab &amp; Analytics
            </p>
          </div>

          <div className="rounded-xl border border-[#253247] bg-[#080f1e]/80 p-4">
            <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
              Project Initialization Status
            </p>
            <p className={`mt-1.5 flex items-center gap-2 text-lg font-semibold ${initSummary.tone}`}>
              <FileCheck2 className="h-5 w-5 shrink-0" aria-hidden="true" />
              {initSummary.label}
            </p>
            <p className="mt-1 text-xs text-slate-500">{initSummary.detail}</p>
          </div>
        </div>
      </section>

      {/* AI Extraction & Semantic Indexing Statistics */}
      <section aria-labelledby="ai-metrics-heading" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 id="ai-metrics-heading" className="text-lg font-semibold text-white">
              AI Extraction & Vector Indexing Metrics
            </h2>
            <p className="text-xs text-slate-400">
              Calculated from actual Phase 3 analysis sessions and Neo4j ↔ ChromaDB index state.
            </p>
          </div>
          <Link
            to="/status"
            className="text-xs font-medium text-cyan-400 hover:text-cyan-300"
          >
            Manage vector backfill →
          </Link>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-6">
          <MetricCard
            label="AI Analysis Requests"
            value={analysisMetrics.total_analysis_requests ?? 0}
            sublabel={`${analysisMetrics.successful_analyses ?? 0} completed`}
            icon={Sparkles}
            accent="cyan"
          />
          <MetricCard
            label="Extracted Facts"
            value={analysisMetrics.total_extracted_facts ?? 0}
            sublabel="Total AI-extracted candidates"
            icon={Layers}
            accent="blue"
          />
          <MetricCard
            label="Avg Extraction Latency"
            value={`${analysisMetrics.average_extraction_latency_ms ?? 0} ms`}
            sublabel="Measured analysis duration"
            icon={Gauge}
            accent="purple"
          />
          <MetricCard
            label="Indexed Memories"
            value={indexingSummary.indexed_count ?? 0}
            sublabel="Synced in ChromaDB"
            icon={Database}
            accent="emerald"
          />
          <MetricCard
            label="Pending Index"
            value={indexingSummary.pending_index_count ?? 0}
            sublabel="Awaiting embedding backfill"
            icon={Clock}
            accent="amber"
          />
          <MetricCard
            label="Failed Index"
            value={indexingSummary.failed_index_count ?? 0}
            sublabel="Neo4j preserved; retryable"
            icon={ShieldAlert}
            accent="amber"
          />
        </div>
      </section>

      {/* Database-Driven Memory & Graph Counts */}
      <section aria-labelledby="memory-stats-heading" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 id="memory-stats-heading" className="text-lg font-semibold text-white">
              Memory Graph Statistics
            </h2>
            <p className="text-xs text-slate-400">
              Live database-driven counts queried from Neo4j and ChromaDB.
            </p>
          </div>
          <span
            className={`rounded-full border px-2.5 py-1 text-[11px] font-medium ${
              dashboard?.database_available
                ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                : 'border-amber-500/30 bg-amber-500/10 text-amber-300'
            }`}
          >
            {dashboard?.database_available
              ? 'Neo4j Graph Connected'
              : dashboard?.database_message || 'Neo4j Unavailable (Counts at 0)'}
          </span>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <MetricCard
            label="Total Memories"
            value={counts.total_memories ?? 0}
            sublabel="All stored memory versions"
            icon={Layers}
            accent="cyan"
          />
          <MetricCard
            label="Current Memories"
            value={counts.current_memories ?? 0}
            sublabel="Active authoritative facts"
            icon={BookOpenCheck}
            accent="emerald"
          />
          <MetricCard
            label="Historical Memories"
            value={counts.historical_memories ?? 0}
            sublabel="Preserved superseded versions"
            icon={History}
            accent="blue"
          />
          <MetricCard
            label="Disputed Memories"
            value={counts.disputed_memories ?? 0}
            sublabel="Contested claims"
            icon={ShieldAlert}
            accent="amber"
          />
          <MetricCard
            label="Pending Review"
            value={counts.pending_review_memories ?? 0}
            sublabel="AI-extracted awaiting review"
            icon={Clock}
            accent="amber"
          />
          <MetricCard
            label="Archived Memories"
            value={counts.archived_memories ?? 0}
            sublabel="Soft-archived records"
            icon={Archive}
            accent="purple"
            muted
          />
          <MetricCard
            label="Total Entities"
            value={counts.total_entities ?? 0}
            sublabel="Canonical normalized entities"
            icon={Share2}
            accent="blue"
          />
          <MetricCard
            label="Total Sources"
            value={counts.total_sources ?? 0}
            sublabel="Registered provenance sources"
            icon={Database}
            accent="cyan"
          />
          <MetricCard
            label="Open Conflicts"
            value={counts.open_conflicts ?? 0}
            sublabel={`${counts.total_conflicts ?? 0} total registered conflicts`}
            icon={ShieldAlert}
            accent="amber"
          />
          <MetricCard
            label="Graph Relationships"
            value={counts.total_graph_relationships ?? 0}
            sublabel={`ChromaDB vectors: ${dashboard?.vector_collection?.record_count ?? 0}`}
            icon={GitBranch}
            accent="purple"
          />
        </div>

        {(counts.total_memories ?? 0) > 0 && (
          <div className="rounded-xl border border-[#253247] bg-[#111d30] p-5">
            <div className="mb-3 flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-200">
                Memory Lifecycle Distribution
              </span>
              <span className="text-[11px] text-slate-400">
                Measured Neo4j &amp; ChromaDB counts
              </span>
            </div>
            <div className="h-44 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={[
                    { status: 'Current', count: counts.current_memories ?? 0, fill: '#22c55e' },
                    { status: 'Historical', count: counts.historical_memories ?? 0, fill: '#3b82f6' },
                    { status: 'Disputed', count: counts.disputed_memories ?? 0, fill: '#f59e0b' },
                    { status: 'Pending Review', count: counts.pending_review_memories ?? 0, fill: '#a855f7' },
                    { status: 'Archived', count: counts.archived_memories ?? 0, fill: '#64748b' },
                  ]}
                  margin={{ top: 8, right: 12, left: -18, bottom: 0 }}
                >
                  <XAxis
                    dataKey="status"
                    tick={{ fill: '#94a3b8', fontSize: 11 }}
                    axisLine={{ stroke: '#253247' }}
                    tickLine={false}
                  />
                  <YAxis
                    allowDecimals={false}
                    tick={{ fill: '#94a3b8', fontSize: 11 }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    cursor={{ fill: 'rgba(34, 211, 238, 0.08)' }}
                    contentStyle={{
                      backgroundColor: '#0d1628',
                      borderColor: '#253247',
                      borderRadius: '0.75rem',
                      fontSize: '12px',
                      color: '#f1f5f9',
                    }}
                  />
                  <Bar dataKey="count" radius={[6, 6, 0, 0]} isAnimationActive={false}>
                    {[
                      { status: 'Current', fill: '#22c55e' },
                      { status: 'Historical', fill: '#3b82f6' },
                      { status: 'Disputed', fill: '#f59e0b' },
                      { status: 'Pending Review', fill: '#a855f7' },
                      { status: 'Archived', fill: '#64748b' },
                    ].map((row) => (
                      <Cell key={row.status} fill={row.fill} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}
      </section>

      <Phase4DashboardSection dashboard={dashboard} />

      <Phase5DashboardSection dashboard={dashboard} />

      {/* Recent Activity & Service Overview */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="space-y-6 xl:col-span-2">
          <section className="rounded-2xl border border-slate-800/80 bg-[#0b1120]/90 p-5">
            <div className="mb-4 flex items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-white">
                  Recent AI Analysis Activity
                </h2>
                <p className="text-xs text-slate-400">
                  Read-only Gemini extraction & semantic matching sessions
                </p>
              </div>
              <Link
                to="/add-memory"
                className="text-xs font-medium text-cyan-400 hover:text-cyan-300"
              >
                New AI Analysis →
              </Link>
            </div>

            {recentAnalyses.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-800 bg-slate-950/50 p-6 text-center text-xs text-slate-400">
                No AI analysis sessions run in the current runtime yet.
              </div>
            ) : (
              <div className="divide-y divide-slate-800/70">
                {recentAnalyses.map((item) => (
                  <div
                    key={item.analysis_id}
                    className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-cyan-300">
                        {item.analysis_id}
                      </span>
                      <span className="text-slate-300">
                        {item.fact_count} fact(s), {item.relationship_count} rel(s)
                      </span>
                    </div>
                    <div className="flex items-center gap-3 font-mono text-[11px] text-slate-500">
                      <span>{item.processing_time_ms} ms</span>
                      <span>{formatDateTime(item.timestamp)}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="rounded-2xl border border-slate-800/80 bg-[#0b1120]/90 p-5">
            <div className="mb-4 flex items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-white">
                  Recent Memory Activity
                </h2>
                <p className="text-xs text-slate-400">
                  Transactional audit trail from Neo4j{' '}
                  <code className="text-slate-300">MemoryEvent</code> nodes
                </p>
              </div>
              <Link
                to="/explorer"
                className="text-xs font-medium text-cyan-400 hover:text-cyan-300"
              >
                Explore all memories →
              </Link>
            </div>

            {recentActivity.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-800 bg-slate-950/50 p-8 text-center">
                <p className="text-sm font-medium text-slate-300">
                  No audit events recorded yet
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {dashboard?.database_available
                    ? 'Add a memory or run the synthetic seed script to observe live audit activity.'
                    : 'Configure and connect Neo4j in backend/.env to store and view audit events.'}
                </p>
              </div>
            ) : (
              <div className="divide-y divide-slate-800/70">
                {recentActivity.map((ev) => (
                  <div
                    key={ev.event_id}
                    className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded bg-cyan-500/15 px-2 py-0.5 font-mono text-[11px] font-medium text-cyan-300">
                          {ev.action}
                        </span>
                        <span className="font-mono text-xs text-slate-300">
                          {ev.memory_id}
                        </span>
                        {ev.new_status && (
                          <MemoryStatusBadge status={ev.new_status} size="sm" />
                        )}
                      </div>
                      <p className="truncate text-xs text-slate-400">{ev.reason}</p>
                    </div>
                    <span className="shrink-0 font-mono text-[11px] text-slate-500">
                      {formatDateTime(ev.timestamp)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>

        <section className="space-y-3 rounded-2xl border border-slate-800/80 bg-[#0b1120]/90 p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-white">Service Connectivity</h2>
            <Link
              to="/status"
              className="inline-flex items-center gap-1 text-xs font-medium text-cyan-400 hover:text-cyan-300"
            >
              <Activity className="h-3.5 w-3.5" aria-hidden="true" />
              Diagnostics
            </Link>
          </div>

          <div className="space-y-3">
            {orderedServices.map((svc) => {
              const Icon = SERVICE_ICONS[svc.service] || Server;
              return (
                <div
                  key={svc.service}
                  className="rounded-xl border border-slate-800/80 bg-slate-950/60 p-3.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <Icon className="h-4 w-4 text-cyan-400" aria-hidden="true" />
                      <span className="text-sm font-medium text-white">
                        {svc.display_name}
                      </span>
                    </div>
                    <StatusBadge status={svc.status} size="sm" />
                  </div>
                  <div className="mt-2 flex items-center justify-between font-mono text-[11px] text-slate-500">
                    <span>{formatLatency(svc.latency_ms)}</span>
                    <span>{formatTimestamp(svc.checked_at)}</span>
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      </div>
    </div>
  );
}
