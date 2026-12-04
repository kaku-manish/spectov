import { ShieldAlert, ShieldCheck } from 'lucide-react';

export default function SourceBadge({
  sourceName,
  sourceType,
  verified = false,
  reliability,
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs ${
        verified
          ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200'
          : 'border-amber-500/30 bg-amber-500/10 text-amber-200'
      }`}
      title={
        reliability !== undefined && reliability !== null
          ? `${sourceType || 'Source'} • Reliability ${(Number(reliability) * 100).toFixed(0)}%`
          : sourceType || 'Source provenance'
      }
    >
      {verified ? (
        <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-emerald-400" aria-hidden="true" />
      ) : (
        <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-amber-400" aria-hidden="true" />
      )}
      <span className="max-w-[160px] truncate font-medium">
        {sourceName || 'Unknown Source'}
      </span>
    </span>
  );
}
