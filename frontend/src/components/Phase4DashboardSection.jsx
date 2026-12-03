import React from 'react';
import { Activity, CheckCircle2, Cpu, RefreshCw, ShieldAlert } from 'lucide-react';
import { Link } from 'react-router-dom';
import { DECISION_ACTION_STYLES } from '../utils/phase4Formatters';

const DECISION_ORDER = ['ADD', 'UPDATE', 'MERGE', 'COEXIST', 'REPLACE', 'REJECT', 'DISPUTE', 'FLAG'];

export default function Phase4DashboardSection({ dashboard }) {
  const counts = dashboard?.counts || {};
  const metrics = dashboard?.decision_metrics || {};
  const byOp = metrics.decisions_by_operation || {};

  return (
    <section aria-labelledby="phase4-reasoning-heading" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 id="phase4-reasoning-heading" className="text-lg font-semibold text-white">
            Phase 4 Reasoning & Decision Engine
          </h2>
          <p className="text-xs text-slate-400">
            Live contradiction resolution, persisted decisions, and Neo4j-to-ChromaDB synchronization metrics.
          </p>
        </div>
        <Link
          to="/conflicts"
          className="text-xs font-medium text-cyan-400 hover:text-cyan-300"
        >
          Open Conflict Center →
        </Link>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-800/80 bg-[#0b1120]/90 p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Total Decisions</span>
            <Cpu className="h-4 w-4 text-cyan-400" />
          </div>
          <p className="mt-2 text-2xl font-bold text-white">
            {counts.total_decisions ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            Persisted MemoryDecision graph nodes
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-[#0b1120]/90 p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Resolved Conflicts</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-400" />
          </div>
          <p className="mt-2 text-2xl font-bold text-white">
            {counts.resolved_conflicts ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            Out of {counts.total_conflicts ?? 0} total conflicts ({counts.open_conflicts ?? 0} open)
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-[#0b1120]/90 p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Pending Vector Sync</span>
            <RefreshCw className="h-4 w-4 text-amber-400" />
          </div>
          <p className="mt-2 text-2xl font-bold text-white">
            {counts.pending_vector_sync ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            Non-archived memories awaiting Chroma sync
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-[#0b1120]/90 p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Avg Reasoning Latency</span>
            <Activity className="h-4 w-4 text-purple-400" />
          </div>
          <p className="mt-2 text-2xl font-bold text-white">
            {metrics.avg_reasoning_latency_ms ?? 0} ms
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            Deterministic multi-engine evaluation time
          </p>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-800/80 bg-[#0b1120]/90 p-4">
        <div className="mb-3 flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-200">
            Decisions by Recommended Operation
          </span>
          <span className="text-[11px] text-slate-500">
            All 8 intelligent operations tracked
          </span>
        </div>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-8">
          {DECISION_ORDER.map((op) => {
            const style = DECISION_ACTION_STYLES[op];
            return (
              <div
                key={op}
                className="rounded-xl border border-slate-800 bg-slate-950/70 px-3 py-2 text-center"
              >
                <span
                  className={`inline-block rounded-full border px-2 py-0.5 text-[10px] font-semibold ${style.badgeClass}`}
                >
                  {op}
                </span>
                <p className="mt-1.5 font-mono text-base font-bold text-white">
                  {byOp[op] ?? 0}
                </p>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
