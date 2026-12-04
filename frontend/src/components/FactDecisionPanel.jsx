import React from 'react';
import { AlertTriangle, Clock, Cpu, GitBranch, Layers, ShieldAlert } from 'lucide-react';
import ConfidenceBreakdown from './ConfidenceBreakdown';
import { getDecisionStyle } from '../utils/phase4Formatters';

const DECISION_ACTIONS = ['ADD', 'UPDATE', 'MERGE', 'COEXIST', 'REPLACE', 'REJECT', 'DISPUTE', 'FLAG'];

export default function FactDecisionPanel({ fact, idx, updateFactField }) {
  const decision = fact?.decision;
  if (!decision) {
    return null;
  }

  const activeAction = fact.selected_action || decision.recommended_action;
  const style = getDecisionStyle(activeAction);
  const affected = decision.affected_entities || [];
  const temp = decision.temporal_assessment;
  const ctx = decision.context_assessment;
  const prov = decision.provenance_assessment;

  return (
    <div className="space-y-3 rounded-2xl border border-[#625BF6]/35 bg-white p-4 text-xs shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Cpu className="h-4 w-4 text-[#625BF6]" />
          <span className="font-heading font-bold text-[#202420]">Phase 4 Decision Recommendation:</span>
          <span className={`rounded-md border px-2.5 py-0.5 font-mono text-[11px] font-bold ${style.badgeClass}`}>
            {activeAction}
          </span>
          <span className="rounded-md border border-[#202420]/15 bg-[#EFEFE8] px-2 py-0.5 font-mono text-[10px] text-[#4C524C]">
            {decision.conflict_type}
          </span>
        </div>

        <label className="inline-flex cursor-pointer items-center gap-1.5 text-[11px] font-semibold text-[#625BF6]">
          <input
            type="checkbox"
            checked={Boolean(fact.apply_decision)}
            onChange={(e) => updateFactField(idx, 'apply_decision', e.target.checked)}
            className="rounded border-[#202420]/30 accent-[#625BF6]"
          />
          <span>Execute Phase 4 Decision on Confirm</span>
        </label>
      </div>

      <p className="leading-relaxed text-[#3A3F3A]">{decision.explanation}</p>

      {decision.reason_codes?.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {decision.reason_codes.map((code) => (
            <span
              key={code}
              className="rounded-md border border-[#202420]/15 bg-[#F7F7F2] px-1.5 py-0.5 font-mono text-[10px] text-[#4C524C]"
            >
              {code}
            </span>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 gap-2 md:grid-cols-3">
        {ctx && (
          <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-2.5">
            <div className="mb-1 flex items-center gap-1 font-semibold text-[#625BF6]">
              <Layers className="h-3.5 w-3.5" />
              <span>Context: {ctx.compatibility}</span>
            </div>
            <p className="text-[11px] leading-snug text-[#4C524C]">{ctx.explanation}</p>
          </div>
        )}
        {temp && (
          <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-2.5">
            <div className="mb-1 flex items-center gap-1 font-semibold text-[#202420]">
              <Clock className="h-3.5 w-3.5 text-[#625BF6]" />
              <span>Temporal: {temp.relation}</span>
            </div>
            <p className="text-[11px] leading-snug text-[#4C524C]">{temp.explanation}</p>
          </div>
        )}
        {prov && (
          <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-2.5">
            <div className="mb-1 flex items-center gap-1 font-semibold text-[#202420]">
              <ShieldAlert className="h-3.5 w-3.5 text-[#E76F51]" />
              <span>Provenance Authority</span>
            </div>
            <p className="text-[11px] leading-snug text-[#4C524C]">{prov.explanation}</p>
          </div>
        )}
      </div>

      <ConfidenceBreakdown confidence={decision.confidence} />

      {affected.length > 0 && (
        <div className="space-y-1.5 rounded-xl border border-[#E76F51]/40 bg-[#E76F51]/10 p-3">
          <div className="flex items-center gap-1.5 font-semibold text-[#9F361C]">
            <GitBranch className="h-3.5 w-3.5 text-[#E76F51]" />
            <span>Affected Dependent Entities ({affected.length})</span>
          </div>
          <div className="space-y-1">
            {affected.map((item) => (
              <div key={item.entity_id} className="text-[11px] text-[#202420]">
                • <strong>{item.canonical_name}</strong> (depth {item.depth}) — {item.impact_note}
              </div>
            ))}
          </div>
        </div>
      )}

      {fact.apply_decision && (
        <div className="grid grid-cols-1 gap-3 border-t border-[#202420]/10 pt-3 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-[11px] font-semibold text-[#202420]">
              Selected Decision Operation
            </label>
            <select
              value={activeAction}
              onChange={(e) => updateFactField(idx, 'selected_action', e.target.value)}
              className="w-full rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-2.5 py-1.5 text-xs text-[#202420] focus:border-[#625BF6] focus:outline-none"
            >
              {DECISION_ACTIONS.map((op) => (
                <option key={op} value={op}>
                  {op}{op === decision.recommended_action ? ' (Recommended)' : ''}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] font-semibold text-[#202420]">
              Audit Reason (optional)
            </label>
            <input
              type="text"
              value={fact.decision_reason || ''}
              onChange={(e) => updateFactField(idx, 'decision_reason', e.target.value)}
              placeholder="Explain why you confirmed/overrode this decision..."
              className="w-full rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-2.5 py-1.5 text-xs text-[#202420] placeholder:text-[#6C726B] focus:border-[#625BF6] focus:outline-none"
            />
          </div>

          {activeAction === 'REPLACE' && (
            <div className="rounded-xl border border-[#E76F51]/50 bg-[#E76F51]/12 p-2.5 sm:col-span-2">
              <label className="flex cursor-pointer items-start gap-2 text-[#8C2D15]">
                <input
                  type="checkbox"
                  checked={Boolean(fact.confirm_replace)}
                  onChange={(e) => updateFactField(idx, 'confirm_replace', e.target.checked)}
                  className="mt-0.5 rounded border-[#E76F51] accent-[#E76F51]"
                />
                <span>
                  <strong>Confirm Explicit Replacement:</strong> Archive the erroneous prior active record and preserve full correction audit trail.
                </span>
              </label>
            </div>
          )}
        </div>
      )}

      {decision.warnings?.length > 0 && (
        <div className="space-y-1 text-[11px] text-[#9F361C]">
          {decision.warnings.map((w, i) => (
            <p key={i} className="flex items-center gap-1.5">
              <AlertTriangle className="h-3 w-3 shrink-0 text-[#E76F51]" />
              <span>{w}</span>
            </p>
          ))}
        </div>
      )}
    </div>
  );
}
