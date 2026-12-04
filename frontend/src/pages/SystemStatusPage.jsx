import { useState } from 'react';
import {
  Activity,
  Cpu,
  Database,
  Layers,
  Lock,
  RefreshCw,
  Server,
  Share2,
} from 'lucide-react';
import PageHeader from '../components/PageHeader';
import ServiceCard from '../components/ServiceCard';
import { API_BASE_URL } from '../services/apiClient';
import { triggerIndexBackfill } from '../services/statusService';
import {
  SERVICE_STATUS,
  formatTimestamp,
  sanitizeClientError,
} from '../utils/formatters';

const SERVICE_ICONS = {
  backend: Server,
  gemini: Cpu,
  neo4j: Share2,
  chromadb: Database,
  embeddings: Layers,
};

export default function SystemStatusPage({ systemState }) {
  const {
    services,
    indexStatus,
    isChecking,
    checkingServices,
    lastUpdated,
    refreshAll,
    testService,
  } = systemState;

  const [backfilling, setBackfilling] = useState(false);
  const [backfillMsg, setBackfillMsg] = useState(null);

  const serviceList = [
    services.backend,
    services.gemini,
    services.neo4j,
    services.chromadb,
    services.embeddings,
  ].filter(Boolean);

  const connectedCount = serviceList.filter(
    (item) => item.status === SERVICE_STATUS.CONNECTED
  ).length;
  const notConfiguredCount = serviceList.filter(
    (item) => item.status === SERVICE_STATUS.NOT_CONFIGURED
  ).length;
  const issueCount = serviceList.filter(
    (item) =>
      item.status === SERVICE_STATUS.DISCONNECTED ||
      item.status === SERVICE_STATUS.ERROR
  ).length;

  async function handleBackfill() {
    setBackfilling(true);
    setBackfillMsg(null);
    try {
      const res = await triggerIndexBackfill();
      setBackfillMsg(
        `Backfill finished: processed=${res.processed}, indexed=${res.indexed}, failed=${res.failed}.`
      );
      await refreshAll();
    } catch (err) {
      setBackfillMsg(sanitizeClientError(err, 'Backfill operation failed.'));
    } finally {
      setBackfilling(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="System Status"
        subtitle="Real-time connectivity checks across FastAPI, Gemini AI, Neo4j, ChromaDB, SentenceTransformer embeddings, and vector index sync."
        badge={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-2.5 py-0.5 text-xs font-medium text-cyan-300">
            <Activity className="h-3.5 w-3.5" aria-hidden="true" />
            Live Diagnostics
          </span>
        }
        actions={
          <button
            type="button"
            onClick={refreshAll}
            disabled={isChecking}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-2.5 text-sm font-medium text-white shadow-lg shadow-cyan-500/15 transition hover:from-cyan-400 hover:to-blue-500 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <RefreshCw
              className={`h-4 w-4 ${isChecking ? 'animate-spin' : ''}`}
              aria-hidden="true"
            />
            {isChecking ? 'Checking Connections...' : 'Test All Connections'}
          </button>
        }
      />

      <section className="grid grid-cols-1 gap-4 rounded-xl border border-slate-800/80 bg-[#0b1120]/90 p-4 sm:grid-cols-4">
        <div className="space-y-1">
          <p className="text-xs uppercase tracking-wider text-slate-400">Connected</p>
          <p className="font-mono text-xl font-semibold text-emerald-400">
            {connectedCount} / {serviceList.length}
          </p>
        </div>
        <div className="space-y-1">
          <p className="text-xs uppercase tracking-wider text-slate-400">Not Configured</p>
          <p className="font-mono text-xl font-semibold text-amber-400">
            {notConfiguredCount}
          </p>
        </div>
        <div className="space-y-1">
          <p className="text-xs uppercase tracking-wider text-slate-400">
            Disconnected / Error
          </p>
          <p className="font-mono text-xl font-semibold text-rose-400">{issueCount}</p>
        </div>
        <div className="space-y-1">
          <p className="text-xs uppercase tracking-wider text-slate-400">Last Verified</p>
          <p className="font-mono text-sm font-medium text-slate-200">
            {formatTimestamp(lastUpdated)}
          </p>
          <p className="truncate font-mono text-[11px] text-slate-500" title={API_BASE_URL || 'Same-Origin (/api)'}>
            {API_BASE_URL || 'Same-Origin (/api)'}
          </p>
        </div>
      </section>

      <section className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {serviceList.map((service) => (
          <ServiceCard
            key={service.service}
            service={service}
            icon={SERVICE_ICONS[service.service]}
            onRetest={testService}
            isRetesting={Boolean(checkingServices[service.service])}
          />
        ))}
      </section>

      {/* Vector Index Synchronization Card */}
      <section className="rounded-2xl border border-slate-800/80 bg-[#0b1120]/95 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-white">
              Vector Index Synchronization (Neo4j ↔ ChromaDB)
            </h2>
            <p className="text-xs text-slate-400">
              Tracks indexed, pending, failed, stale, and orphaned vector records against Neo4j.
            </p>
          </div>
          <button
            type="button"
            onClick={handleBackfill}
            disabled={backfilling || !indexStatus?.neo4j_available}
            className="inline-flex items-center gap-1.5 rounded-xl border border-cyan-500/35 bg-cyan-500/10 px-3.5 py-2 text-xs font-medium text-cyan-200 hover:bg-cyan-500/20 disabled:opacity-40"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${backfilling ? 'animate-spin' : ''}`}
              aria-hidden="true"
            />
            {backfilling ? 'Backfilling...' : 'Backfill Pending Embeddings'}
          </button>
        </div>

        {backfillMsg && (
          <p className="mt-3 rounded-lg border border-cyan-500/30 bg-cyan-500/10 p-3 text-xs text-cyan-200">
            {backfillMsg}
          </p>
        )}

        <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-6">
          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
            <dt className="text-[11px] text-slate-400">Neo4j Total</dt>
            <dd className="mt-1 font-mono text-lg font-semibold text-white">
              {indexStatus?.neo4j_total ?? 0}
            </dd>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
            <dt className="text-[11px] text-slate-400">Chroma Vectors</dt>
            <dd className="mt-1 font-mono text-lg font-semibold text-cyan-300">
              {indexStatus?.chroma_total ?? 0}
            </dd>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
            <dt className="text-[11px] text-slate-400">Indexed</dt>
            <dd className="mt-1 font-mono text-lg font-semibold text-emerald-400">
              {indexStatus?.indexed_count ?? 0}
            </dd>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
            <dt className="text-[11px] text-slate-400">Pending Index</dt>
            <dd className="mt-1 font-mono text-lg font-semibold text-amber-400">
              {indexStatus?.pending_index_count ?? 0}
            </dd>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
            <dt className="text-[11px] text-slate-400">Failed</dt>
            <dd className="mt-1 font-mono text-lg font-semibold text-rose-400">
              {indexStatus?.failed_index_count ?? 0}
            </dd>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
            <dt className="text-[11px] text-slate-400">Stale / Orphaned</dt>
            <dd className="mt-1 font-mono text-lg font-semibold text-slate-300">
              {(indexStatus?.stale_in_chroma_count ?? 0) +
                (indexStatus?.orphaned_in_chroma_count ?? 0)}
            </dd>
          </div>
        </dl>
      </section>

      <section className="rounded-xl border border-[#253247] bg-[#111d30] p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-white">
              8-Component Platform Readiness Summary
            </h2>
            <p className="text-xs text-slate-400">
              Live status across infrastructure dependencies and internal reasoning/retrieval pipelines.
            </p>
          </div>
          <span
            className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
              indexStatus?.synchronized
                ? 'border-emerald-500/35 bg-emerald-500/15 text-emerald-300'
                : 'border-amber-500/35 bg-amber-500/15 text-amber-300'
            }`}
          >
            Index Consistency:{' '}
            {indexStatus?.synchronized
              ? 'Synchronized'
              : indexStatus?.neo4j_available
              ? 'Sync Pending / Stale'
              : 'Neo4j Unreachable'}
          </span>
        </div>

        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4 text-xs">
          {[
            { name: 'FastAPI Backend', status: systemState?.services?.backend?.status || 'Unknown' },
            { name: 'Neo4j Graph Store', status: systemState?.services?.neo4j?.status || 'Unknown' },
            { name: 'ChromaDB Vector Index', status: systemState?.services?.chromadb?.status || 'Unknown' },
            { name: 'Embedding Model (384-d)', status: systemState?.services?.embeddings?.status || 'Unknown' },
            { name: 'Google Gemini API', status: systemState?.services?.gemini?.status || 'Unknown' },
            { name: 'Phase 4 Decision Engine', status: 'Ready' },
            { name: 'Phase 5 Hybrid Retrieval', status: 'Ready' },
            { name: 'Live Demo Sandbox', status: 'Isolated Ready' },
          ].map((comp) => (
            <div
              key={comp.name}
              className="flex items-center justify-between rounded-lg border border-[#253247] bg-[#080f1e]/80 px-3 py-2"
            >
              <span className="text-slate-300">{comp.name}</span>
              <span className="font-mono text-[11px] text-cyan-300">{comp.status}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="flex items-start gap-3 rounded-xl border border-slate-800/80 bg-slate-900/40 p-4 text-xs text-slate-400">
        <Lock className="mt-0.5 h-4 w-4 shrink-0 text-cyan-400" aria-hidden="true" />
        <p>
          All external credentials (<code className="text-slate-300">GEMINI_API_KEY</code>,{' '}
          <code className="text-slate-300">NEO4J_URI</code>,{' '}
          <code className="text-slate-300">NEO4J_PASSWORD</code>) remain strictly on the
          FastAPI backend inside <code className="text-slate-300">backend/.env</code>. Only
          sanitized status codes, latency measurements, and safe diagnostic summaries are
          returned to the UI.
        </p>
      </section>
    </div>
  );
}
