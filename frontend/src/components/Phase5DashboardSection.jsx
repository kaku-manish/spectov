import React from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  GitBranch,
  History,
  MessageSquare,
  Sparkles,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { formatDateTime } from '../utils/formatters';

const MODE_BADGE = {
  answered: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  insufficient_evidence: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  clarification_required: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
};

export default function Phase5DashboardSection({ dashboard }) {
  const qm = dashboard?.query_metrics || {};
  const recent = Array.isArray(qm.recent_questions) ? qm.recent_questions : [];

  return (
    <section aria-labelledby="phase5-qa-heading" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 id="phase5-qa-heading" className="text-lg font-semibold text-white">
            Phase 5 Retrieval &amp; Evidence-Based QA
          </h2>
          <p className="text-xs text-slate-400">
            Live context-aware hybrid retrieval, temporal filtering, citation checks, and conversational assistant metrics.
          </p>
        </div>
        <Link
          to="/ask"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-cyan-400 hover:text-cyan-300"
        >
          <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
          Open Ask MemoryMesh →
        </Link>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-[#253247] bg-[#111d30] p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Questions Asked</span>
            <MessageSquare className="h-4 w-4 text-cyan-400" aria-hidden="true" />
          </div>
          <p className="mt-2 font-mono text-2xl font-bold text-white">
            {qm.total_questions_asked ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            Operational runtime query count
          </p>
        </div>

        <div className="rounded-xl border border-[#253247] bg-[#111d30] p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Successfully Answered</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-400" aria-hidden="true" />
          </div>
          <p className="mt-2 font-mono text-2xl font-bold text-white">
            {qm.successfully_answered ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            Insufficient evidence: {qm.insufficient_evidence_responses ?? 0}
          </p>
        </div>

        <div className="rounded-xl border border-[#253247] bg-[#111d30] p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Conflict-Aware / Historical</span>
            <GitBranch className="h-4 w-4 text-amber-400" aria-hidden="true" />
          </div>
          <p className="mt-2 font-mono text-2xl font-bold text-white">
            {qm.conflict_aware_responses ?? 0}
            <span className="ml-2 text-sm font-normal text-slate-400">
              / {qm.historical_retrieval_requests ?? 0} hist
            </span>
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            Context-scoped requests: {qm.context_specific_requests ?? 0}
          </p>
        </div>

        <div className="rounded-xl border border-[#253247] bg-[#111d30] p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Avg QA Latency</span>
            <Activity className="h-4 w-4 text-purple-400" aria-hidden="true" />
          </div>
          <p className="mt-2 font-mono text-2xl font-bold text-white">
            {qm.avg_retrieval_latency_ms ?? 0} ms
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            Retrieval avg · Gen avg {qm.avg_generation_latency_ms ?? 0} ms
          </p>
        </div>
      </div>

      {recent.length > 0 && (
        <div className="rounded-xl border border-[#253247] bg-[#111d30] p-4">
          <div className="mb-3 flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-200">
              Recent Ask MemoryMesh Queries
            </span>
            <Link to="/ask" className="text-[11px] text-cyan-400 hover:text-cyan-300">
              Ask a Question →
            </Link>
          </div>
          <div className="space-y-2">
            {recent.slice(0, 5).map((item) => (
              <div
                key={item.query_id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-800 bg-slate-950/70 px-3 py-2 text-xs"
              >
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium text-slate-100">{item.question}</p>
                  <p className="text-[11px] text-slate-500">
                    Intent: <span className="font-mono text-slate-300">{item.intent}</span> ·{' '}
                    {formatDateTime(item.timestamp)}
                  </p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <span
                    className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${
                      item.insufficient_evidence
                        ? MODE_BADGE.insufficient_evidence
                        : MODE_BADGE.answered
                    }`}
                  >
                    {item.insufficient_evidence ? 'insufficient_evidence' : 'answered'}
                  </span>
                  <span className="font-mono text-[11px] text-slate-500">
                    {Math.round(
                      (Number(item.retrieval_latency_ms || 0) +
                        Number(item.generation_latency_ms || 0)) *
                        10
                    ) / 10}{' '}
                    ms
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
