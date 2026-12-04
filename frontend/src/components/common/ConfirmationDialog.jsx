import { useEffect } from 'react';
import { AlertTriangle, Loader2, X } from 'lucide-react';

export default function ConfirmationDialog({
  open = false,
  title = 'Confirm Action',
  description = '',
  confirmLabel = 'Confirm',
  cancelLabel = 'Cancel',
  tone = 'warning', // warning | danger | primary
  loading = false,
  onConfirm,
  onCancel,
}) {
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => {
      if (e.key === 'Escape' && !loading && onCancel) onCancel();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, loading, onCancel]);

  if (!open) return null;

  const confirmStyle =
    tone === 'danger'
      ? 'bg-[#E76F51] hover:bg-[#D85C3E] text-white border border-[#202420] font-bold'
      : tone === 'primary'
      ? 'atlas-pill-lime font-bold'
      : 'bg-[#D5F24B] hover:bg-[#C8E933] text-[#202420] border border-[#202420] font-bold';

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#202420]/50 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
    >
      <div className="atlas-card-tactile w-full max-w-md p-6">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-[#202420]/25 bg-[#E76F51]/15 text-[#E76F51]">
              <AlertTriangle className="h-4 w-4" aria-hidden="true" />
            </div>
            <h2 id="confirm-dialog-title" className="font-heading text-base font-bold text-[#202420]">
              {title}
            </h2>
          </div>
          <button
            type="button"
            disabled={loading}
            onClick={onCancel}
            className="rounded-lg p-1 text-[#5C635C] hover:bg-[#EFEFE8] hover:text-[#202420]"
            aria-label="Close confirmation dialog"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {description && <p className="mt-3 text-xs leading-relaxed text-[#4C524C]">{description}</p>}

        <div className="mt-6 flex items-center justify-end gap-2.5">
          <button
            type="button"
            disabled={loading}
            onClick={onCancel}
            className="rounded-xl border border-[#202420]/25 bg-[#F7F7F2] px-4 py-2 text-xs font-semibold text-[#202420] hover:bg-[#EFEFE8] disabled:opacity-50"
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            disabled={loading}
            onClick={onConfirm}
            className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs transition-colors disabled:opacity-60 ${confirmStyle}`}
          >
            {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
            <span>{confirmLabel}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
