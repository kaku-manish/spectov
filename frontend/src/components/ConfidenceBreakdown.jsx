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
  high: 'bg-[#D5F24B]/80 text-[#202420] border-[#202420]/30',
  medium: 'bg-[#FDE68A]/70 text-[#78350F] border-[#D97706]/40',
  low: 'bg-[#E76F51]/15 text-[#9F361C] border-[#E76F51]/45',
};

const BAR_STYLES = {
  high: 'bg-[#625BF6]',
  medium: 'bg-[#D97706]',
  low: 'bg-[#E76F51]',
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
    <div className="space-y-2.5 rounded-xl border border-[#202420]/15 bg-[#F7F7F2] p-3.5 text-xs text-[#202420]">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 font-heading font-bold text-[#202420]">
          <ShieldCheck className="h-3.5 w-3.5 text-[#625BF6]" />
          <span>Heuristic Evidence Strength</span>
        </div>
        <div className="flex items-center gap-2">
          {confidence.policy_version && (
            <span className="rounded border border-[#202420]/15 bg-white px-1.5 py-0.5 font-mono text-[10px] text-[#5C635C]">
              Policy v{confidence.policy_version}
            </span>
          )}
          <span
            className={`inline-flex items-center rounded-full border px-2 py-0.5 font-mono text-[11px] font-bold uppercase ${bandStyle}`}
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
              <div className="flex items-center justify-between text-[11px] text-[#3A3F3A]">
                <span>
                  {label}{' '}
                  <span className="text-[#6C726B]">({weightPct}%)</span>
                </span>
                <span className="font-mono font-semibold text-[#202420]">{pct}%</span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full border border-[#202420]/10 bg-[#E6E6DE]">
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
        <div className="border-t border-[#202420]/10 pt-2">
          <div className="mb-1 flex items-center gap-1 text-[11px] font-semibold text-[#9F361C]">
            <AlertTriangle className="h-3 w-3 text-[#E76F51]" />
            <span>Evidence Gaps</span>
          </div>
          <div className="flex flex-wrap gap-1">
            {missing.map((flag) => (
              <span
                key={flag}
                className="rounded border border-[#E76F51]/40 bg-[#E76F51]/10 px-1.5 py-0.5 font-mono text-[10px] text-[#9F361C]"
              >
                {flag}
              </span>
            ))}
          </div>
        </div>
      )}

      {!compact && confidence.disclaimer && (
        <p className="text-[10px] leading-snug text-[#5C635C]">
          {confidence.disclaimer}
        </p>
      )}
    </div>
  );
}
