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
    <div className="space-y-3 rounded-xl border border-indigo-500/30 bg-slate-900/75 p-4 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Cpu className="h-4 w-4 text-indigo-400" />
          <span className="font-semibold text-white">Phase 4 Decision Recommendation:</span>
          <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${style.badgeClass}`}>
            {activeAction}
          </span>
          <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-300">
            {decision.conflict_type}
          </span>
        </div>

        <label className="inline-flex items-center gap-1.5 text-[11px] text-cyan-300 cursor-pointer">
          <input
            type="checkbox"
            checked={Boolean(fact.apply_decision)}
            onChange={(e) => updateFactField(idx, 'apply_decision', e.target.checked)}
            className="rounded border-slate-600 bg-slate-950 text-cyan-500"
          />
          <span>Execute Phase 4 Decision on Confirm</span>
        </label>
      </div>

      <p className="leading-relaxed text-slate-200">{decision.explanation}</p>

      {/* Reason codes */}
      {decision.reason_codes?.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {decision.reason_codes.map((code) => (
            <span
              key={code}
              className="rounded border border-slate-700 bg-slate-950 px-1.5 py-0.5 font-mono text-[10px] text-slate-300"
            >
              {code}
            </span>
          ))}
        </div>
      )}

      {/* Temporal, Context & Provenance side-by-side summary */}
      <div className="grid grid-cols-1 gap-2 md:grid-cols-3">
        {ctx && (
          <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-2.5">
            <div className="flex items-center gap-1 font-medium text-cyan-300 mb-1">
              <Layers className="h-3.5 w-3.5" />
              <span>Context: {ctx.compatibility}</span>
            </div>
            <p className="text-[11px] text-slate-400 leading-snug">{ctx.explanation}</p>
          </div>
        )}
        {temp && (
          <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-2.5">
            <div className="flex items-center gap-1 font-medium text-purple-300 mb-1">
              <Clock className="h-3.5 w-3.5" />
              <span>Temporal: {temp.relation}</span>
            </div>
            <p className="text-[11px] text-slate-400 leading-snug">{temp.explanation}</p>
          </div>
        )}
        {prov && (
          <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-2.5">
            <div className="flex items-center gap-1 font-medium text-emerald-300 mb-1">
              <ShieldAlert className="h-3.5 w-3.5" />
              <span>Provenance Authority</span>
            </div>
            <p className="text-[11px] text-slate-400 leading-snug">{prov.explanation}</p>
          </div>
        )}
      </div>

      {/* Confidence Breakdown component */}
      <ConfidenceBreakdown confidence={decision.confidence} />

      {/* Upstream Dependency Impact */}
      {affected.length > 0 && (
        <div className="rounded-lg border border-amber-500/35 bg-amber-500/10 p-3 space-y-1.5">
          <div className="flex items-center gap-1.5 font-semibold text-amber-300">
            <GitBranch className="h-3.5 w-3.5" />
            <span>Affected Dependent Entities ({affected.length})</span>
          </div>
          <div className="space-y-1">
            {affected.map((item) => (
              <div key={item.entity_id} className="text-[11px] text-amber-100">
                • <strong>{item.canonical_name}</strong> (depth {item.depth}) — {item.impact_note}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Operator action override & explicit REPLACE safety confirmation */}
      {fact.apply_decision && (
        <div className="grid grid-cols-1 gap-3 border-t border-slate-800 pt-3 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-300">
              Selected Decision Operation
            </label>
            <select
              value={activeAction}
              onChange={(e) => updateFactField(idx, 'selected_action', e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
            >
              {DECISION_ACTIONS.map((op) => (
                <option key={op} value={op}>
                  {op}{op === decision.recommended_action ? ' (Recommended)' : ''}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-300">
              Audit Reason (optional)
            </label>
            <input
              type="text"
              value={fact.decision_reason || ''}
              onChange={(e) => updateFactField(idx, 'decision_reason', e.target.value)}
              placeholder="Explain why you confirmed/overrode this decision..."
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
            />
          </div>

          {activeAction === 'REPLACE' && (
            <div className="sm:col-span-2 rounded-lg border border-rose-500/40 bg-rose-500/10 p-2.5">
              <label className="flex items-start gap-2 text-rose-200 cursor-pointer">
                <input
                  type="checkbox"
                  checked={Boolean(fact.confirm_replace)}
                  onChange={(e) => updateFactField(idx, 'confirm_replace', e.target.checked)}
                  className="mt-0.5 rounded border-rose-500 bg-slate-950"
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
        <div className="space-y-1 text-[11px] text-amber-300">
          {decision.warnings.map((w, i) => (
            <p key={i} className="flex items-center gap-1.5">
              <AlertTriangle className="h-3 w-3 shrink-0" />
              <span>{w}</span>
            </p>
          ))}
        </div>
      )}
    </div>
  );
}
