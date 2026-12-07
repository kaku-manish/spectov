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
          ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
          : 'border-[#E76F51]/35 bg-orange-50 text-[#9F361C]'
      }`}
      title={
        reliability !== undefined && reliability !== null
          ? `${sourceType || 'Source'} · Reliability ${(Number(reliability) * 100).toFixed(0)}%`
          : sourceType || 'Source provenance'
      }
    >
      {verified ? (
        <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-emerald-700" aria-hidden="true" />
      ) : (
        <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-[#E76F51]" aria-hidden="true" />
      )}
      <span className="max-w-[180px] truncate font-medium">
        {sourceName || 'Unknown Source'}
      </span>
    </span>
  );
}
