import { Clock, Lock, Server, Settings } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import StatusBadge from '../components/StatusBadge';
import { API_BASE_URL } from '../services/apiClient';
import { SERVICE_STATUS } from '../utils/formatters';

export default function SettingsPage({ systemState }) {
  const { health, services } = systemState;
  const backendStatus = services?.backend?.status || SERVICE_STATUS.CHECKING;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        subtitle="Runtime environment overview and future MemoryMesh conflict-policy configuration."
        badge={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-purple-500/30 bg-purple-500/10 px-3 py-0.5 text-xs font-medium text-purple-300">
            <Clock className="h-3.5 w-3.5" aria-hidden="true" />
            Coming in Future Phase
          </span>
        }
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-slate-800/80 bg-[#0b1120]/95 p-6">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-slate-800 bg-slate-900 text-cyan-400">
                <Server className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <h2 className="text-base font-semibold text-white">
                  Active Runtime Metadata
                </h2>
                <p className="text-xs text-slate-400">
                  Read-only non-sensitive configuration reported by frontend & backend
                </p>
              </div>
            </div>
            <StatusBadge status={backendStatus} size="sm" />
          </div>

          <dl className="mt-5 space-y-3 border-t border-slate-800/80 pt-4 text-sm">
            <div className="flex items-center justify-between gap-4">
              <dt className="text-slate-400">Frontend API Base URL</dt>
              <dd className="font-mono text-xs text-cyan-300">{API_BASE_URL}</dd>
            </div>
            <div className="flex items-center justify-between gap-4">
              <dt className="text-slate-400">Application Name</dt>
              <dd className="font-mono text-xs text-slate-200">
                {health?.app_name || 'MemoryMesh'}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-4">
              <dt className="text-slate-400">Current Milestone</dt>
              <dd className="font-mono text-xs text-cyan-300">
                {health?.phase || 'Phase 3.1 — Stabilization and Validation'}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-4">
              <dt className="text-slate-400">Backend Version</dt>
              <dd className="font-mono text-xs text-slate-200">
                {health?.version ? `v${health.version}` : 'Unavailable'}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-4">
              <dt className="text-slate-400">Environment</dt>
              <dd className="font-mono text-xs text-slate-200">
                {health?.environment || 'Unavailable'}
              </dd>
            </div>
          </dl>

          <div className="mt-5 flex items-start gap-2.5 rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs text-slate-400">
            <Lock className="mt-0.5 h-4 w-4 shrink-0 text-cyan-400" aria-hidden="true" />
            <span>
              API keys and database passwords are managed exclusively in{' '}
              <code className="text-slate-300">backend/.env</code> and are never exposed to
              the browser.
            </span>
          </div>
        </section>

        <section className="rounded-2xl border border-slate-800/80 bg-[#0b1120]/95 p-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-purple-500/25 bg-purple-500/10 text-purple-400">
              <Settings className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-white">
                Planned Memory & Policy Controls
              </h2>
              <p className="text-xs text-slate-400">
                Scheduled for Phase 4 (policies) & Phase 6 (UI completion)
              </p>
            </div>
          </div>

          <ul className="mt-5 space-y-2.5 border-t border-slate-800/80 pt-4 text-sm text-slate-300">
            <li>• Conflict resolution thresholds (ADD / UPDATE / MERGE / REPLACE / REJECT / COEXIST)</li>
            <li>• Embedding model & ChromaDB collection retention parameters</li>
            <li>• Source trust weighting and temporal decay policies</li>
            <li>• Neo4j graph pruning and audit snapshot preferences</li>
          </ul>
        </section>
      </div>
    </div>
  );
}
