import { AlertTriangle, ShieldCheck } from 'lucide-react';

const FACTOR_LABELS = [
  { key: 'source_reliability', label: 'Source Reliability', weightFallback: 0.35 },
  { key: 'independent_corroboration', label: 'Independent Corroboration', weightFallback: 0.25 },
  { key: 'temporal_quality', label: 'Temporal Specificity', weightFallback: 0.15 },
  { key: 'context_quality', label: 'Context Completeness', weightFallback: 0.15 },
  { key: 'evidence_consistency', label: 'Evidence Consistency', weightFallback: 0.10 },
];

const BAND_STYLES = {
  high: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  medium: 'bg-amber-50 text-amber-800 border-amber-200',
  low: 'bg-orange-50 text-[#9F361C] border-[#E76F51]/40',
};

const BAR_STYLES = {
  high: 'bg-[#625BF6]',
  medium: 'bg-amber-500',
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
    <div className="space-y-2.5 rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-3.5 text-xs text-[#1C201C]">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 font-heading font-semibold text-[#1C201C]">
          <ShieldCheck className="h-3.5 w-3.5 text-[#625BF6]" />
          <span>Confidence Breakdown</span>
        </div>
        <span
          className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-semibold capitalize ${bandStyle}`}
        >
          {scorePct}% · {band}
        </span>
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
              <div className="flex items-center justify-between text-[11px] text-[#4B524B]">
                <span>
                  {label}{' '}
                  <span className="text-[#6B726B]">({weightPct}%)</span>
                </span>
                <span className="font-mono font-medium text-[#1C201C]">{pct}%</span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#E5E5DF]">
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
        <div className="border-t border-[#1C201C]/10 pt-2">
          <div className="mb-1 flex items-center gap-1 text-[11px] font-semibold text-[#9F361C]">
            <AlertTriangle className="h-3 w-3 text-[#E76F51]" />
            <span>Evidence Gaps</span>
          </div>
          <div className="flex flex-wrap gap-1">
            {missing.map((flag) => (
              <span
                key={flag}
                className="rounded border border-[#E76F51]/35 bg-orange-50 px-1.5 py-0.5 font-mono text-[10px] text-[#9F361C]"
              >
                {flag}
              </span>
            ))}
          </div>
        </div>
      )}

      {!compact && confidence.disclaimer && (
        <p className="text-[11px] leading-snug text-[#6B726B]">
          {confidence.disclaimer}
        </p>
      )}
    </div>
  );
}
