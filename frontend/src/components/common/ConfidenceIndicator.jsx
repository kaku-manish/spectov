const BAND_STYLES = {
  high: {
    bar: 'bg-[#625BF6]',
    text: 'text-[#3F37C9]',
    label: 'High',
  },
  medium: {
    bar: 'bg-[#D97706]',
    text: 'text-[#92400E]',
    label: 'Medium',
  },
  low: {
    bar: 'bg-[#E76F51]',
    text: 'text-[#9F361C]',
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
    return <span className="font-mono text-xs text-[#6C726B]">Unscored</span>;
  }

  const numeric = Math.max(0, Math.min(1, Number(score)));
  const resolvedBand =
    band || (numeric >= 0.78 ? 'high' : numeric >= 0.5 ? 'medium' : 'low');
  const style = BAND_STYLES[String(resolvedBand).toLowerCase()] || BAND_STYLES.medium;

  return (
    <div className={`inline-flex items-center gap-2 ${compact ? 'min-w-[84px]' : 'min-w-[116px]'}`}>
      <span className={`font-mono text-xs font-bold ${style.text}`}>
        {numeric.toFixed(2)}
      </span>
      {showBar && (
        <div
          className="h-2 w-14 overflow-hidden rounded-full border border-[#202420]/15 bg-[#EFEFE8]"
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
        <span className="text-[11px] font-medium capitalize text-[#5C635C]">({style.label})</span>
      )}
    </div>
  );
}
