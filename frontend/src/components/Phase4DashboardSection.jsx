import {
  Activity,
  CheckCircle2,
  Cpu,
  RefreshCw,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  Bar,
  BarChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { DECISION_ACTION_STYLES } from '../utils/phase4Formatters';

const DECISION_ORDER = ['ADD', 'UPDATE', 'MERGE', 'COEXIST', 'REPLACE', 'REJECT', 'DISPUTE', 'FLAG'];

const BAR_COLORS = {
  ADD: '#22c55e',
  UPDATE: '#3b82f6',
  MERGE: '#22d3ee',
  COEXIST: '#a855f7',
  REPLACE: '#fb7185',
  REJECT: '#ef4444',
  DISPUTE: '#f59e0b',
  FLAG: '#94a3b8',
};

export default function Phase4DashboardSection({ dashboard }) {
  const counts = dashboard?.counts || {};
  const metrics = dashboard?.decision_metrics || {};
  const byOp = metrics.decisions_by_operation || {};

  const chartData = DECISION_ORDER.map((op) => ({
    operation: op,
    count: Number(byOp[op] || 0),
  }));
  const hasAnyDecisions = chartData.some((item) => item.count > 0);

  return (
    <section aria-labelledby="phase4-reasoning-heading" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 id="phase4-reasoning-heading" className="text-lg font-semibold text-white">
            Reasoning &amp; Conflict Decision Engine
          </h2>
          <p className="text-xs text-slate-400">
            Live contradiction resolution, persisted decisions, and Neo4j-to-ChromaDB synchronization metrics.
          </p>
        </div>
        <div className="flex items-center gap-4">
          <Link
            to="/decisions"
            className="text-xs font-medium text-slate-300 hover:text-cyan-300"
          >
            Decision History →
          </Link>
          <Link
            to="/conflicts"
            className="text-xs font-medium text-cyan-400 hover:text-cyan-300"
          >
            Open Conflict Center →
          </Link>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-[#253247] bg-[#111d30] p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Total Decisions</span>
            <Cpu className="h-4 w-4 text-cyan-400" aria-hidden="true" />
          </div>
          <p className="mt-2 font-mono text-2xl font-bold text-white">
            {counts.total_decisions ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            Persisted MemoryDecision graph nodes
          </p>
        </div>

        <div className="rounded-xl border border-[#253247] bg-[#111d30] p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Resolved Conflicts</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-400" aria-hidden="true" />
          </div>
          <p className="mt-2 font-mono text-2xl font-bold text-white">
            {counts.resolved_conflicts ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            Out of {counts.total_conflicts ?? 0} total conflicts ({counts.open_conflicts ?? 0} open)
          </p>
        </div>

        <div className="rounded-xl border border-[#253247] bg-[#111d30] p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Pending Vector Sync</span>
            <RefreshCw className="h-4 w-4 text-amber-400" aria-hidden="true" />
          </div>
          <p className="mt-2 font-mono text-2xl font-bold text-white">
            {counts.pending_vector_sync ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            Non-archived memories awaiting Chroma sync
          </p>
        </div>

        <div className="rounded-xl border border-[#253247] bg-[#111d30] p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Avg Reasoning Latency</span>
            <Activity className="h-4 w-4 text-purple-400" aria-hidden="true" />
          </div>
          <p className="mt-2 font-mono text-2xl font-bold text-white">
            {metrics.avg_reasoning_latency_ms ?? 0} ms
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            Deterministic multi-engine evaluation time
          </p>
        </div>
      </div>

      <div className="rounded-xl border border-[#253247] bg-[#111d30] p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs font-semibold text-slate-200">
            Decision Distribution by Operation
          </span>
          <span className="text-[11px] text-slate-400">
            Active: {counts.current_memories ?? 0} | Historical: {counts.historical_memories ?? 0} | Disputed: {counts.disputed_memories ?? 0} | Archived: {counts.archived_memories ?? 0}
          </span>
        </div>

        {hasAnyDecisions ? (
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}>
                <XAxis
                  dataKey="operation"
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
                  {chartData.map((entry) => (
                    <Cell key={entry.operation} fill={BAR_COLORS[entry.operation] || '#22d3ee'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-8">
            {DECISION_ORDER.map((op) => {
              const style = DECISION_ACTION_STYLES[op] || DECISION_ACTION_STYLES.FLAG;
              const val = byOp[op] ?? 0;
              return (
                <div
                  key={op}
                  className="rounded-lg border border-[#253247] bg-[#080f1e]/80 px-3 py-2 text-center"
                >
                  <span
                    className={`inline-block rounded-full border px-2 py-0.5 text-[10px] font-semibold ${style.badge}`}
                  >
                    {op}
                  </span>
                  <p className="mt-1.5 font-mono text-base font-bold text-white">{val}</p>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
