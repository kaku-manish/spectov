import React from 'react';
import {
  Activity,
  CheckCircle2,
  GitBranch,
  MessageSquare,
  Sparkles,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { formatDateTime } from '../utils/formatters';

const MODE_BADGE = {
  answered: 'bg-[#D5F24B]/80 text-[#202420] border-[#202420]/30 font-semibold',
  insufficient_evidence: 'bg-[#E76F51]/15 text-[#9F361C] border-[#E76F51]/45 font-semibold',
  clarification_required: 'bg-[#625BF6]/12 text-[#3F37C9] border-[#625BF6]/35 font-semibold',
};

export default function Phase5DashboardSection({ dashboard }) {
  const qm = dashboard?.query_metrics || {};
  const recent = Array.isArray(qm.recent_questions) ? qm.recent_questions : [];

  return (
    <section aria-labelledby="phase5-qa-heading" className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-2 border-b border-[#202420]/12 pb-3">
        <div>
          <h2 id="phase5-qa-heading" className="font-heading text-lg font-bold text-[#202420]">
            Phase 5 Retrieval &amp; Evidence-Based QA
          </h2>
          <p className="text-xs text-[#5C635C]">
            Live context-aware hybrid retrieval, temporal filtering, citation checks, and conversational assistant metrics.
          </p>
        </div>
        <Link
          to="/ask"
          className="inline-flex items-center gap-1.5 rounded-lg border border-[#202420]/20 bg-white px-2.5 py-1 text-xs font-semibold text-[#625BF6] hover:border-[#202420] hover:bg-[#D5F24B] hover:text-[#202420]"
        >
          <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
          Open Ask MemoryMesh →
        </Link>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="atlas-card p-4">
          <div className="flex items-center justify-between text-xs text-[#5C635C]">
            <span className="font-mono text-[10px] font-semibold uppercase tracking-wider">
              Questions Asked
            </span>
            <MessageSquare className="h-4 w-4 text-[#625BF6]" aria-hidden="true" />
          </div>
          <p className="mt-2 font-heading text-2xl font-bold text-[#202420]">
            {qm.total_questions_asked ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-[#5C635C]">
            Operational runtime query count
          </p>
        </div>

        <div className="atlas-card p-4">
          <div className="flex items-center justify-between text-xs text-[#5C635C]">
            <span className="font-mono text-[10px] font-semibold uppercase tracking-wider">
              Successfully Answered
            </span>
            <CheckCircle2 className="h-4 w-4 text-[#202420]" aria-hidden="true" />
          </div>
          <p className="mt-2 font-heading text-2xl font-bold text-[#202420]">
            {qm.successfully_answered ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-[#5C635C]">
            Insufficient evidence: {qm.insufficient_evidence_responses ?? 0}
          </p>
        </div>

        <div className="atlas-card p-4">
          <div className="flex items-center justify-between text-xs text-[#5C635C]">
            <span className="font-mono text-[10px] font-semibold uppercase tracking-wider">
              Conflict-Aware / Historical
            </span>
            <GitBranch className="h-4 w-4 text-[#E76F51]" aria-hidden="true" />
          </div>
          <p className="mt-2 font-heading text-2xl font-bold text-[#202420]">
            {qm.conflict_aware_responses ?? 0}
            <span className="ml-2 font-mono text-sm font-normal text-[#5C635C]">
              / {qm.historical_retrieval_requests ?? 0} hist
            </span>
          </p>
          <p className="mt-1 text-[11px] text-[#5C635C]">
            Context-scoped requests: {qm.context_specific_requests ?? 0}
          </p>
        </div>

        <div className="atlas-card p-4">
          <div className="flex items-center justify-between text-xs text-[#5C635C]">
            <span className="font-mono text-[10px] font-semibold uppercase tracking-wider">
              Avg QA Latency
            </span>
            <Activity className="h-4 w-4 text-[#625BF6]" aria-hidden="true" />
          </div>
          <p className="mt-2 font-heading text-2xl font-bold text-[#202420]">
            {qm.avg_retrieval_latency_ms ?? 0} ms
          </p>
          <p className="mt-1 text-[11px] text-[#5C635C]">
            Retrieval avg · Gen avg {qm.avg_generation_latency_ms ?? 0} ms
          </p>
        </div>
      </div>

      {recent.length > 0 && (
        <div className="atlas-card p-4">
          <div className="mb-3 flex items-center justify-between">
            <span className="font-heading text-sm font-bold text-[#202420]">
              Recent Ask MemoryMesh Queries
            </span>
            <Link to="/ask" className="text-xs font-semibold text-[#625BF6] hover:underline">
              Ask a Question →
            </Link>
          </div>
          <div className="space-y-2">
            {recent.slice(0, 5).map((item) => (
              <div
                key={item.query_id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#202420]/12 bg-[#F7F7F2] px-3 py-2.5 text-xs"
              >
                <div className="min-w-0 flex-1">
                  <p className="truncate font-semibold text-[#202420]">{item.question}</p>
                  <p className="text-[11px] text-[#5C635C]">
                    Intent: <span className="font-mono text-[#625BF6]">{item.intent}</span> ·{' '}
                    {formatDateTime(item.timestamp)}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <span
                    className={`rounded-full border px-2 py-0.5 font-mono text-[10px] ${
                      item.insufficient_evidence
                        ? MODE_BADGE.insufficient_evidence
                        : MODE_BADGE.answered
                    }`}
                  >
                    {item.insufficient_evidence ? 'insufficient_evidence' : 'answered'}
                  </span>
                  <span className="font-mono text-[11px] font-medium text-[#4C524C]">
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
