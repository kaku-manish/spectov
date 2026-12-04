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
          ? 'border-[#202420]/25 bg-[#D5F24B]/60 text-[#202420]'
          : 'border-[#E76F51]/40 bg-[#E76F51]/12 text-[#9F361C]'
      }`}
      title={
        reliability !== undefined && reliability !== null
          ? `${sourceType || 'Source'} • Reliability ${(Number(reliability) * 100).toFixed(0)}%`
          : sourceType || 'Source provenance'
      }
    >
      {verified ? (
        <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-[#202420]" aria-hidden="true" />
      ) : (
        <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-[#E76F51]" aria-hidden="true" />
      )}
      <span className="max-w-[160px] truncate font-medium">
        {sourceName || 'Unknown Source'}
      </span>
    </span>
  );
}
