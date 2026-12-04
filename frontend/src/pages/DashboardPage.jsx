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
      tone: 'text-[#625BF6]',
    };
  }
  if (backendStatus === SERVICE_STATUS.CONNECTED && chromaStatus === SERVICE_STATUS.CONNECTED) {
    return {
      label: 'Initialized',
      detail: 'Backend, extraction engines & vector store ready',
      tone: 'text-[#202420]',
    };
  }
  if (backendStatus === SERVICE_STATUS.CONNECTED) {
    return {
      label: 'Partially Initialized',
      detail: 'Backend online; inspect System Status for storage details',
      tone: 'text-[#9F361C]',
    };
  }
  return {
    label: 'Backend Offline',
    detail: 'Start FastAPI server to verify environment initialization',
    tone: 'text-[#9F361C]',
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
      {/* Split Asymmetric Neural Atlas Command Hero */}
      <section className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className="atlas-card-tactile flex flex-col justify-between p-6 sm:p-8 xl:col-span-8">
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="inline-flex items-center gap-2 rounded-full border border-[#202420] bg-[#D5F24B] px-3 py-1 font-mono text-[11px] font-bold text-[#202420]">
                <span className="h-1.5 w-1.5 rounded-full bg-[#202420]" />
                Problem Statement ID: SNH-AI-03
              </div>
              <span className="font-mono text-xs text-[#5C635C]">
                {appVersion} · {health?.environment || 'development'}
              </span>
            </div>

            <div className="space-y-2">
              <BrandLogo size="lg" />
              <h1 className="sr-only">MemoryMesh Neural Atlas Dashboard</h1>
              <p className="max-w-2xl text-sm leading-relaxed text-[#3A3F3A] sm:text-base">
                Conflict-Aware Long-Term AI Memory — Gemini natural-language fact extraction,
                entity resolution, SentenceTransformer semantic matching, and authoritative
                Neo4j graph persistence.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2.5 pt-1">
              <button
                type="button"
                onClick={refreshAll}
                disabled={isChecking}
                className="inline-flex items-center gap-2 rounded-xl border border-[#202420]/25 bg-[#F7F7F2] px-4 py-2 text-xs font-bold text-[#202420] transition hover:border-[#202420] hover:bg-[#EFEFE8] disabled:cursor-not-allowed disabled:opacity-60"
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${isChecking ? 'animate-spin' : ''}`}
                  aria-hidden="true"
                />
                Refresh
              </button>

              <Link
                to="/demo"
                className="atlas-pill-lime inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-bold"
              >
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                Live Demo Lab
              </Link>

              <Link
                to="/add-memory"
                className="inline-flex items-center gap-2 rounded-xl border border-[#202420] bg-[#625BF6] px-4 py-2 text-xs font-bold text-white shadow-[2px_2px_0px_0px_#202420] transition hover:bg-[#524BE5]"
              >
                <PlusCircle className="h-3.5 w-3.5" aria-hidden="true" />
                Analyze &amp; Add Memory
              </Link>

              <Link
                to="/graph"
                className="inline-flex items-center gap-2 rounded-xl border border-[#202420]/30 bg-white px-4 py-2 text-xs font-bold text-[#202420] transition hover:border-[#202420] hover:bg-[#EFEFE8]"
              >
                <Share2 className="h-3.5 w-3.5 text-[#625BF6]" aria-hidden="true" />
                Memory Graph
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </div>
          </div>

          <div className="mt-6 grid grid-cols-1 gap-3 border-t border-[#202420]/12 pt-5 sm:grid-cols-3">
            <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3.5">
              <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
                Application Version
              </p>
              <p className="mt-1 font-heading text-lg font-bold text-[#202420]">
                {appVersion}
              </p>
              <p className="mt-0.5 text-[11px] text-[#5C635C]">
                Environment: {health?.environment || 'Unknown (Backend offline)'}
              </p>
            </div>

            <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3.5">
              <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
                Current Platform Stage
              </p>
              <p className="mt-1 font-heading text-sm font-bold text-[#625BF6]">
                {currentPhase}
              </p>
              <p className="mt-0.5 text-[11px] text-[#5C635C]">
                Graph Memory, Grounded QA &amp; Live Demo Lab
              </p>
            </div>

            <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3.5">
              <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
                Project Initialization
              </p>
              <p className={`mt-1 flex items-center gap-2 font-heading text-base font-bold ${initSummary.tone}`}>
                <FileCheck2 className="h-4 w-4 shrink-0 text-[#625BF6]" aria-hidden="true" />
                {initSummary.label}
              </p>
              <p className="mt-0.5 text-[11px] text-[#5C635C]">{initSummary.detail}</p>
            </div>
          </div>
        </div>

        {/* Right Hero Column: Live Engine Pulse Monitor */}
        <section className="atlas-card flex flex-col justify-between p-5 xl:col-span-4">
          <div>
            <div className="mb-3 flex items-center justify-between border-b border-[#202420]/10 pb-2.5">
              <div>
                <h2 className="font-heading text-base font-bold text-[#202420]">
                  Service Connectivity
                </h2>
                <p className="text-[11px] text-[#5C635C]">Live engine telemetry matrix</p>
              </div>
              <Link
                to="/status"
                className="inline-flex items-center gap-1 rounded-lg border border-[#202420]/15 bg-[#F7F7F2] px-2.5 py-1 text-xs font-semibold text-[#625BF6] hover:bg-[#D5F24B] hover:text-[#202420]"
              >
                <Activity className="h-3.5 w-3.5" aria-hidden="true" />
                Diagnostics
              </Link>
            </div>

            <div className="space-y-2.5">
              {orderedServices.map((svc) => {
                const Icon = SERVICE_ICONS[svc.service] || Server;
                return (
                  <div
                    key={svc.service}
                    className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] px-3.5 py-2.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2.5">
                        <Icon className="h-4 w-4 text-[#625BF6]" aria-hidden="true" />
                        <span className="text-xs font-bold text-[#202420]">
                          {svc.display_name}
                        </span>
                      </div>
                      <StatusBadge status={svc.status} size="sm" />
                    </div>
                    <div className="mt-1.5 flex items-center justify-between font-mono text-[10px] text-[#5C635C]">
                      <span>{formatLatency(svc.latency_ms)}</span>
                      <span>{formatTimestamp(svc.checked_at)}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <Link
            to="/evaluation"
            className="mt-4 flex items-center justify-between rounded-xl border border-[#202420]/15 bg-[#EFEFE8] px-3.5 py-2.5 text-xs font-semibold text-[#202420] hover:bg-[#D5F24B]"
          >
            <span>Inspect Phase 7 Benchmarks</span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </section>
      </section>

      {/* AI Extraction & Semantic Indexing Statistics */}
      <section aria-labelledby="ai-metrics-heading" className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-2 border-b border-[#202420]/12 pb-3">
          <div>
            <h2 id="ai-metrics-heading" className="font-heading text-lg font-bold text-[#202420]">
              AI Extraction &amp; Vector Indexing Metrics
            </h2>
            <p className="text-xs text-[#5C635C]">
              Calculated from actual Phase 3 analysis sessions and Neo4j ↔ ChromaDB index state.
            </p>
          </div>
          <Link
            to="/status"
            className="text-xs font-semibold text-[#625BF6] hover:underline"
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
            accent="lime"
          />
          <MetricCard
            label="Extracted Facts"
            value={analysisMetrics.total_extracted_facts ?? 0}
            sublabel="Total AI-extracted candidates"
            icon={Layers}
            accent="indigo"
          />
          <MetricCard
            label="Avg Extraction Latency"
            value={`${analysisMetrics.average_extraction_latency_ms ?? 0} ms`}
            sublabel="Measured analysis duration"
            icon={Gauge}
            accent="indigo"
          />
          <MetricCard
            label="Indexed Memories"
            value={indexingSummary.indexed_count ?? 0}
            sublabel="Synced in ChromaDB"
            icon={Database}
            accent="lime"
          />
          <MetricCard
            label="Pending Index"
            value={indexingSummary.pending_index_count ?? 0}
            sublabel="Awaiting embedding backfill"
            icon={Clock}
            accent="sage"
          />
          <MetricCard
            label="Failed Index"
            value={indexingSummary.failed_index_count ?? 0}
            sublabel="Neo4j preserved; retryable"
            icon={ShieldAlert}
            accent="terracotta"
          />
        </div>
      </section>

      {/* Database-Driven Memory & Graph Counts */}
      <section aria-labelledby="memory-stats-heading" className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-2 border-b border-[#202420]/12 pb-3">
          <div>
            <h2 id="memory-stats-heading" className="font-heading text-lg font-bold text-[#202420]">
              Memory Graph Statistics
            </h2>
            <p className="text-xs text-[#5C635C]">
              Live database-driven counts queried from Neo4j and ChromaDB.
            </p>
          </div>
          <span
            className={`rounded-full border px-3 py-1 font-mono text-[11px] font-semibold ${
              dashboard?.database_available
                ? 'border-[#202420]/30 bg-[#D5F24B] text-[#202420]'
                : 'border-[#E76F51]/45 bg-[#E76F51]/14 text-[#9F361C]'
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
            accent="indigo"
          />
          <MetricCard
            label="Current Memories"
            value={counts.current_memories ?? 0}
            sublabel="Active authoritative facts"
            icon={BookOpenCheck}
            accent="lime"
          />
          <MetricCard
            label="Historical Memories"
            value={counts.historical_memories ?? 0}
            sublabel="Preserved superseded versions"
            icon={History}
            accent="sage"
          />
          <MetricCard
            label="Disputed Memories"
            value={counts.disputed_memories ?? 0}
            sublabel="Contested claims"
            icon={ShieldAlert}
            accent="terracotta"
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
            accent="sage"
            muted
          />
          <MetricCard
            label="Total Entities"
            value={counts.total_entities ?? 0}
            sublabel="Canonical normalized entities"
            icon={Share2}
            accent="indigo"
          />
          <MetricCard
            label="Total Sources"
            value={counts.total_sources ?? 0}
            sublabel="Registered provenance sources"
            icon={Database}
            accent="lime"
          />
          <MetricCard
            label="Open Conflicts"
            value={counts.open_conflicts ?? 0}
            sublabel={`${counts.total_conflicts ?? 0} total registered conflicts`}
            icon={ShieldAlert}
            accent="terracotta"
          />
          <MetricCard
            label="Graph Relationships"
            value={counts.total_graph_relationships ?? 0}
            sublabel={`ChromaDB vectors: ${dashboard?.vector_collection?.record_count ?? 0}`}
            icon={GitBranch}
            accent="indigo"
          />
        </div>

        {(counts.total_memories ?? 0) > 0 && (
          <div className="atlas-card p-5">
            <div className="mb-3 flex items-center justify-between">
              <span className="font-heading text-sm font-bold text-[#202420]">
                Memory Lifecycle Distribution
              </span>
              <span className="font-mono text-[11px] text-[#5C635C]">
                Measured Neo4j &amp; ChromaDB counts
              </span>
            </div>
            <div className="h-44 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={[
                    { status: 'Current', count: counts.current_memories ?? 0, fill: '#D5F24B' },
                    { status: 'Historical', count: counts.historical_memories ?? 0, fill: '#625BF6' },
                    { status: 'Disputed', count: counts.disputed_memories ?? 0, fill: '#E76F51' },
                    { status: 'Pending Review', count: counts.pending_review_memories ?? 0, fill: '#D97706' },
                    { status: 'Archived', count: counts.archived_memories ?? 0, fill: '#717871' },
                  ]}
                  margin={{ top: 8, right: 12, left: -18, bottom: 0 }}
                >
                  <XAxis
                    dataKey="status"
                    tick={{ fill: '#4C524C', fontSize: 11, fontFamily: 'JetBrains Mono' }}
                    axisLine={{ stroke: '#202420' }}
                    tickLine={false}
                  />
                  <YAxis
                    allowDecimals={false}
                    tick={{ fill: '#4C524C', fontSize: 11, fontFamily: 'JetBrains Mono' }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    cursor={{ fill: 'rgba(98, 91, 246, 0.08)' }}
                    contentStyle={{
                      backgroundColor: '#FFFFFF',
                      borderColor: '#202420',
                      borderRadius: '0.75rem',
                      fontSize: '12px',
                      color: '#202420',
                    }}
                  />
                  <Bar dataKey="count" radius={[6, 6, 0, 0]} isAnimationActive={false} stroke="#202420" strokeWidth={1}>
                    {[
                      { status: 'Current', fill: '#D5F24B' },
                      { status: 'Historical', fill: '#625BF6' },
                      { status: 'Disputed', fill: '#E76F51' },
                      { status: 'Pending Review', fill: '#D97706' },
                      { status: 'Archived', fill: '#717871' },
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

      {/* Bottom Twin Editorial Ledgers */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="atlas-card p-5">
          <div className="mb-4 flex items-center justify-between gap-2">
            <div>
              <h2 className="font-heading text-base font-bold text-[#202420]">
                Recent AI Analysis Activity
              </h2>
              <p className="text-xs text-[#5C635C]">
                Read-only Gemini extraction &amp; semantic matching sessions
              </p>
            </div>
            <Link
              to="/add-memory"
              className="text-xs font-semibold text-[#625BF6] hover:underline"
            >
              New AI Analysis →
            </Link>
          </div>

          {recentAnalyses.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[#202420]/20 bg-[#F7F7F2] p-6 text-center text-xs text-[#5C635C]">
              No AI analysis sessions run in the current runtime yet.
            </div>
          ) : (
            <div className="divide-y divide-[#202420]/10">
              {recentAnalyses.map((item) => (
                <div
                  key={item.analysis_id}
                  className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono font-semibold text-[#625BF6]">
                      {item.analysis_id}
                    </span>
                    <span className="text-[#3A3F3A]">
                      {item.fact_count} fact(s), {item.relationship_count} rel(s)
                    </span>
                  </div>
                  <div className="flex items-center gap-3 font-mono text-[11px] text-[#5C635C]">
                    <span>{item.processing_time_ms} ms</span>
                    <span>{formatDateTime(item.timestamp)}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="atlas-card p-5">
          <div className="mb-4 flex items-center justify-between gap-2">
            <div>
              <h2 className="font-heading text-base font-bold text-[#202420]">
                Recent Memory Activity
              </h2>
              <p className="text-xs text-[#5C635C]">
                Transactional audit trail from Neo4j{' '}
                <code className="rounded bg-[#EFEFE8] px-1 text-[#202420]">MemoryEvent</code> nodes
              </p>
            </div>
            <Link
              to="/explorer"
              className="text-xs font-semibold text-[#625BF6] hover:underline"
            >
              Explore all memories →
            </Link>
          </div>

          {recentActivity.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[#202420]/20 bg-[#F7F7F2] p-6 text-center">
              <p className="font-heading text-sm font-bold text-[#202420]">
                No audit events recorded yet
              </p>
              <p className="mt-1 text-xs text-[#5C635C]">
                {dashboard?.database_available
                  ? 'Add a memory or run the synthetic seed script to observe live audit activity.'
                  : 'Configure and connect Neo4j in backend/.env to store and view audit events.'}
              </p>
            </div>
          ) : (
            <div className="divide-y divide-[#202420]/10">
              {recentActivity.map((ev) => (
                <div
                  key={ev.event_id}
                  className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded border border-[#625BF6]/30 bg-[#625BF6]/10 px-2 py-0.5 font-mono text-[11px] font-bold text-[#3F37C9]">
                        {ev.action}
                      </span>
                      <span className="font-mono text-xs font-medium text-[#202420]">
                        {ev.memory_id}
                      </span>
                      {ev.new_status && (
                        <MemoryStatusBadge status={ev.new_status} size="sm" />
                      )}
                    </div>
                    <p className="truncate text-xs text-[#4C524C]">{ev.reason}</p>
                  </div>
                  <span className="shrink-0 font-mono text-[11px] text-[#5C635C]">
                    {formatDateTime(ev.timestamp)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
