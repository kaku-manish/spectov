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
  ADD: '#D5F24B',
  UPDATE: '#625BF6',
  MERGE: '#202420',
  COEXIST: '#4338CA',
  REPLACE: '#E76F51',
  REJECT: '#C84A2A',
  DISPUTE: '#EA580C',
  FLAG: '#717871',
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
      <div className="flex flex-wrap items-end justify-between gap-2 border-b border-[#202420]/12 pb-3">
        <div>
          <h2 id="phase4-reasoning-heading" className="font-heading text-lg font-bold text-[#202420]">
            Reasoning &amp; Conflict Decision Engine
          </h2>
          <p className="text-xs text-[#5C635C]">
            Live contradiction detection, persisted decisions, and Neo4j-to-ChromaDB vector parity.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Link
            to="/decisions"
            className="text-xs font-semibold text-[#4C524C] hover:text-[#625BF6]"
          >
            Decision History →
          </Link>
          <Link
            to="/conflicts"
            className="rounded-lg border border-[#202420]/20 bg-white px-2.5 py-1 text-xs font-semibold text-[#E76F51] hover:border-[#202420] hover:bg-[#D5F24B] hover:text-[#202420]"
          >
            Conflict Center →
          </Link>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="atlas-card p-4">
          <div className="flex items-center justify-between text-xs text-[#5C635C]">
            <span className="font-mono uppercase tracking-wider text-[10px] font-semibold">
              Total Decisions
            </span>
            <Cpu className="h-4 w-4 text-[#625BF6]" aria-hidden="true" />
          </div>
          <p className="mt-2 font-heading text-2xl font-bold text-[#202420]">
            {counts.total_decisions ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-[#5C635C]">
            Persisted MemoryDecision graph nodes
          </p>
        </div>

        <div className="atlas-card p-4">
          <div className="flex items-center justify-between text-xs text-[#5C635C]">
            <span className="font-mono uppercase tracking-wider text-[10px] font-semibold">
              Resolved Conflicts
            </span>
            <CheckCircle2 className="h-4 w-4 text-[#202420]" aria-hidden="true" />
          </div>
          <p className="mt-2 font-heading text-2xl font-bold text-[#202420]">
            {counts.resolved_conflicts ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-[#5C635C]">
            Out of {counts.total_conflicts ?? 0} total conflicts ({counts.open_conflicts ?? 0} open)
          </p>
        </div>

        <div className="atlas-card p-4">
          <div className="flex items-center justify-between text-xs text-[#5C635C]">
            <span className="font-mono uppercase tracking-wider text-[10px] font-semibold">
              Pending Vector Sync
            </span>
            <RefreshCw className="h-4 w-4 text-[#E76F51]" aria-hidden="true" />
          </div>
          <p className="mt-2 font-heading text-2xl font-bold text-[#202420]">
            {counts.pending_vector_sync ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-[#5C635C]">
            Non-archived memories awaiting Chroma sync
          </p>
        </div>

        <div className="atlas-card p-4">
          <div className="flex items-center justify-between text-xs text-[#5C635C]">
            <span className="font-mono uppercase tracking-wider text-[10px] font-semibold">
              Avg Reasoning Latency
            </span>
            <Activity className="h-4 w-4 text-[#625BF6]" aria-hidden="true" />
          </div>
          <p className="mt-2 font-heading text-2xl font-bold text-[#202420]">
            {metrics.avg_reasoning_latency_ms ?? 0} ms
          </p>
          <p className="mt-1 text-[11px] text-[#5C635C]">
            Deterministic multi-engine evaluation time
          </p>
        </div>
      </div>

      <div className="atlas-card p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <span className="font-heading text-sm font-bold text-[#202420]">
            Decision Distribution by Operation
          </span>
          <span className="font-mono text-[11px] text-[#5C635C]">
            Active: {counts.current_memories ?? 0} | Historical: {counts.historical_memories ?? 0} | Disputed: {counts.disputed_memories ?? 0} | Archived: {counts.archived_memories ?? 0}
          </span>
        </div>

        {hasAnyDecisions ? (
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}>
                <XAxis
                  dataKey="operation"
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
                  {chartData.map((entry) => (
                    <Cell key={entry.operation} fill={BAR_COLORS[entry.operation] || '#625BF6'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-8">
            {DECISION_ORDER.map((op) => {
              const style = DECISION_ACTION_STYLES[op] || DECISION_ACTION_STYLES.FLAG;
              const val = byOp[op] ?? 0;
              return (
                <div
                  key={op}
                  className="rounded-xl border border-[#202420]/15 bg-[#F7F7F2] px-3 py-2.5 text-center"
                >
                  <span
                    className={`inline-block rounded-md border px-2 py-0.5 font-mono text-[10px] font-bold ${style.badgeClass}`}
                  >
                    {op}
                  </span>
                  <p className="mt-1.5 font-heading text-lg font-bold text-[#202420]">{val}</p>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
