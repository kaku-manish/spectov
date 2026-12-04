const BAND_STYLES = {
  high: {
    bar: 'bg-emerald-400',
    text: 'text-emerald-300',
    label: 'High',
  },
  medium: {
    bar: 'bg-amber-400',
    text: 'text-amber-300',
    label: 'Medium',
  },
  low: {
    bar: 'bg-rose-400',
    text: 'text-rose-300',
    label: 'Low',
  },
};

export default function ConfidenceIndicator({
  score,
  band,
  showBar = true,
  compact = false,
}) {
  if (score === null || score === undefined || Number.isNaN(Number(score))) {
    return <span className="text-xs text-slate-500">Unscored</span>;
  }

  const numeric = Math.max(0, Math.min(1, Number(score)));
  const resolvedBand =
    band || (numeric >= 0.78 ? 'high' : numeric >= 0.5 ? 'medium' : 'low');
  const style = BAND_STYLES[String(resolvedBand).toLowerCase()] || BAND_STYLES.medium;

  return (
    <div className={`inline-flex items-center gap-2 ${compact ? 'min-w-[84px]' : 'min-w-[116px]'}`}>
      <span className={`font-mono text-xs font-semibold ${style.text}`}>
        {numeric.toFixed(2)}
      </span>
      {showBar && (
        <div
          className="h-1.5 w-14 overflow-hidden rounded-full bg-slate-800"
          role="progressbar"
          aria-valuenow={Math.round(numeric * 100)}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label={`Evidence strength ${numeric.toFixed(2)} (${style.label})`}
        >
          <div
            className={`h-full rounded-full ${style.bar}`}
            style={{ width: `${Math.round(numeric * 100)}%` }}
          />
        </div>
      )}
      {!compact && (
        <span className="text-[11px] capitalize text-slate-400">({style.label})</span>
      )}
    </div>
  );
}
