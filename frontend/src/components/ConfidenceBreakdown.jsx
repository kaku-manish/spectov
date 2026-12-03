import React from 'react';
import { AlertTriangle, ShieldCheck } from 'lucide-react';

const FACTOR_LABELS = [
  { key: 'source_reliability', label: 'Source Reliability', weightFallback: 0.35 },
  { key: 'independent_corroboration', label: 'Independent Corroboration', weightFallback: 0.25 },
  { key: 'temporal_quality', label: 'Temporal Specificity', weightFallback: 0.15 },
  { key: 'context_quality', label: 'Context Completeness', weightFallback: 0.15 },
  { key: 'evidence_consistency', label: 'Evidence Consistency', weightFallback: 0.10 },
];

const BAND_STYLES = {
  high: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  medium: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  low: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
};

const BAR_STYLES = {
  high: 'bg-emerald-400',
  medium: 'bg-amber-400',
  low: 'bg-rose-400',
};

export default function ConfidenceBreakdown({ confidence, compact = false }) {
  if (!confidence || typeof confidence.confidence_score !== 'number') {
    return null;
  }

  const scorePct = Math.round(confidence.confidence_score * 100);
  const band = (confidence.strength_band || 'medium').toLowerCase();
  const bandStyle = BAND_STYLES[band] || BAND_STYLES.medium;
  const factors = confidence.factors || {};
  const weights = confidence.weights || {};
  const missing = Array.isArray(confidence.missing_evidence)
    ? confidence.missing_evidence
    : [];

  return (
    <div className="rounded-lg border border-slate-700/80 bg-slate-900/70 p-3 text-xs text-slate-200 space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 font-medium text-slate-100">
          <ShieldCheck className="h-3.5 w-3.5 text-cyan-400" />
          <span>Heuristic Evidence Strength</span>
        </div>
        <div className="flex items-center gap-2">
          {confidence.policy_version && (
            <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-400 border border-slate-700">
              Policy v{confidence.policy_version}
            </span>
          )}
          <span
            className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-semibold uppercase ${bandStyle}`}
          >
            {scorePct}% · {band}
          </span>
        </div>
      </div>

      <div className="space-y-1.5">
        {FACTOR_LABELS.map(({ key, label, weightFallback }) => {
          const val = typeof factors[key] === 'number' ? factors[key] : 0;
          const pct = Math.round(Math.max(0, Math.min(1, val)) * 100);
          const weightPct = Math.round(
            (typeof weights[key] === 'number' ? weights[key] : weightFallback) * 100
          );
          const barBand = val >= 0.75 ? 'high' : val >= 0.45 ? 'medium' : 'low';
          return (
            <div key={key} className="space-y-0.5">
              <div className="flex items-center justify-between text-[11px] text-slate-300">
                <span>
                  {label}{' '}
                  <span className="text-slate-500">({weightPct}%)</span>
                </span>
                <span className="font-mono text-slate-200">{pct}%</span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                <div
                  className={`h-full rounded-full transition-all ${BAR_STYLES[barBand]}`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>

      {missing.length > 0 && (
        <div className="pt-1 border-t border-slate-800/80">
          <div className="flex items-center gap-1 text-[11px] font-medium text-amber-300 mb-1">
            <AlertTriangle className="h-3 w-3" />
            <span>Evidence Gaps</span>
          </div>
          <div className="flex flex-wrap gap-1">
            {missing.map((flag) => (
              <span
                key={flag}
                className="rounded border border-amber-500/30 bg-amber-500/10 px-1.5 py-0.5 text-[10px] font-mono text-amber-200"
              >
                {flag}
              </span>
            ))}
          </div>
        </div>
      )}

      {!compact && confidence.disclaimer && (
        <p className="text-[10px] leading-snug text-slate-400">
          {confidence.disclaimer}
        </p>
      )}
    </div>
  );
}
