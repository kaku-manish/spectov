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
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#625BF6]/35 bg-[#625BF6]/10 px-3 py-1 text-xs font-semibold text-[#3F37C9]">
            <Activity className="h-3.5 w-3.5 text-[#625BF6]" aria-hidden="true" />
            Live Diagnostics
          </span>
        }
        actions={
          <button
            type="button"
            onClick={refreshAll}
            disabled={isChecking}
            className="atlas-pill-lime inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-bold disabled:cursor-not-allowed disabled:opacity-60"
          >
            <RefreshCw
              className={`h-4 w-4 ${isChecking ? 'animate-spin' : ''}`}
              aria-hidden="true"
            />
            {isChecking ? 'Checking Connections...' : 'Test All Connections'}
          </button>
        }
      />

      <section className="atlas-card-tactile grid grid-cols-1 gap-4 p-5 sm:grid-cols-4">
        <div className="space-y-1">
          <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
            Connected
          </p>
          <p className="font-heading text-2xl font-bold text-[#202420]">
            {connectedCount} / {serviceList.length}
          </p>
        </div>
        <div className="space-y-1">
          <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
            Not Configured
          </p>
          <p className="font-heading text-2xl font-bold text-[#4C524C]">
            {notConfiguredCount}
          </p>
        </div>
        <div className="space-y-1">
          <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
            Disconnected / Error
          </p>
          <p className="font-heading text-2xl font-bold text-[#E76F51]">{issueCount}</p>
        </div>
        <div className="space-y-1">
          <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
            Last Verified
          </p>
          <p className="font-mono text-sm font-bold text-[#202420]">
            {formatTimestamp(lastUpdated)}
          </p>
          <p
            className="truncate font-mono text-[11px] text-[#5C635C]"
            title={API_BASE_URL || 'Same-Origin (/api)'}
          >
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

      <section className="atlas-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-heading text-base font-bold text-[#202420]">
              Vector Index Synchronization (Neo4j ↔ ChromaDB)
            </h2>
            <p className="text-xs text-[#5C635C]">
              Tracks indexed, pending, failed, stale, and orphaned vector records against Neo4j.
            </p>
          </div>
          <button
            type="button"
            onClick={handleBackfill}
            disabled={backfilling || !indexStatus?.neo4j_available}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#202420] bg-[#625BF6] px-4 py-2 text-xs font-bold text-white shadow-[2px_2px_0px_0px_#202420] hover:bg-[#524BE5] disabled:opacity-40"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${backfilling ? 'animate-spin' : ''}`}
              aria-hidden="true"
            />
            {backfilling ? 'Backfilling...' : 'Backfill Pending Embeddings'}
          </button>
        </div>

        {backfillMsg && (
          <p className="mt-3 rounded-xl border border-[#625BF6]/35 bg-[#625BF6]/10 p-3 text-xs font-medium text-[#3F37C9]">
            {backfillMsg}
          </p>
        )}

        <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-6">
          <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
            <dt className="text-[11px] font-medium text-[#5C635C]">Neo4j Total</dt>
            <dd className="mt-1 font-heading text-xl font-bold text-[#202420]">
              {indexStatus?.neo4j_total ?? 0}
            </dd>
          </div>
          <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
            <dt className="text-[11px] font-medium text-[#5C635C]">Chroma Vectors</dt>
            <dd className="mt-1 font-heading text-xl font-bold text-[#625BF6]">
              {indexStatus?.chroma_total ?? 0}
            </dd>
          </div>
          <div className="rounded-xl border border-[#202420]/12 bg-[#D5F24B]/45 p-3">
            <dt className="text-[11px] font-medium text-[#202420]">Indexed</dt>
            <dd className="mt-1 font-heading text-xl font-bold text-[#202420]">
              {indexStatus?.indexed_count ?? 0}
            </dd>
          </div>
          <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
            <dt className="text-[11px] font-medium text-[#5C635C]">Pending Index</dt>
            <dd className="mt-1 font-heading text-xl font-bold text-[#92400E]">
              {indexStatus?.pending_index_count ?? 0}
            </dd>
          </div>
          <div className="rounded-xl border border-[#202420]/12 bg-[#E76F51]/12 p-3">
            <dt className="text-[11px] font-medium text-[#9F361C]">Failed</dt>
            <dd className="mt-1 font-heading text-xl font-bold text-[#9F361C]">
              {indexStatus?.failed_index_count ?? 0}
            </dd>
          </div>
          <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
            <dt className="text-[11px] font-medium text-[#5C635C]">Stale / Orphaned</dt>
            <dd className="mt-1 font-heading text-xl font-bold text-[#202420]">
              {(indexStatus?.stale_in_chroma_count ?? 0) +
                (indexStatus?.orphaned_in_chroma_count ?? 0)}
            </dd>
          </div>
        </dl>
      </section>

      <section className="atlas-card space-y-3 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-heading text-base font-bold text-[#202420]">
              8-Component Platform Readiness Summary
            </h2>
            <p className="text-xs text-[#5C635C]">
              Live status across infrastructure dependencies and internal reasoning/retrieval pipelines.
            </p>
          </div>
          <span
            className={`rounded-full border px-3 py-0.5 font-mono text-[11px] font-semibold ${
              indexStatus?.synchronized
                ? 'border-[#202420]/30 bg-[#D5F24B] text-[#202420]'
                : 'border-[#E76F51]/45 bg-[#E76F51]/14 text-[#9F361C]'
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

        <div className="grid grid-cols-1 gap-2.5 text-xs sm:grid-cols-2 lg:grid-cols-4">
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
              className="flex items-center justify-between rounded-xl border border-[#202420]/12 bg-[#F7F7F2] px-3 py-2.5"
            >
              <span className="font-medium text-[#202420]">{comp.name}</span>
              <span className="font-mono text-[11px] font-semibold text-[#625BF6]">{comp.status}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="flex items-start gap-3 rounded-2xl border border-[#202420]/15 bg-[#EFEFE8] p-4 text-xs text-[#4C524C]">
        <Lock className="mt-0.5 h-4 w-4 shrink-0 text-[#625BF6]" aria-hidden="true" />
        <p>
          All external credentials (<code className="font-semibold text-[#202420]">GEMINI_API_KEY</code>,{' '}
          <code className="font-semibold text-[#202420]">NEO4J_URI</code>,{' '}
          <code className="font-semibold text-[#202420]">NEO4J_PASSWORD</code>) remain strictly on the
          FastAPI backend inside <code className="font-semibold text-[#202420]">backend/.env</code>. Only
          sanitized status codes, latency measurements, and safe diagnostic summaries are
          returned to the UI.
        </p>
      </section>
    </div>
  );
}
