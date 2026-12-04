import { AlertTriangle, RefreshCw } from 'lucide-react';

export default function ErrorState({
  title = 'Unable to load requested data',
  message = 'A backend or database dependency could not complete this request.',
  onRetry = null,
}) {
  return (
    <div
      className="flex flex-col gap-3 rounded-2xl border border-[#E76F51]/50 bg-[#E76F51]/10 p-5 sm:flex-row sm:items-center sm:justify-between"
      role="alert"
    >
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-[#E76F51]" aria-hidden="true" />
        <div>
          <h3 className="font-heading text-sm font-bold text-[#8C2D15]">{title}</h3>
          <p className="mt-1 text-xs text-[#9F361C]">{message}</p>
        </div>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex shrink-0 items-center gap-1.5 rounded-xl border border-[#202420] bg-white px-3 py-1.5 text-xs font-semibold text-[#202420] hover:bg-[#D5F24B]"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Retry</span>
        </button>
      )}
    </div>
  );
}
