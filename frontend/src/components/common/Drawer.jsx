import { useEffect } from 'react';
import { X } from 'lucide-react';

export default function Drawer({
  open = false,
  title = 'Inspector',
  subtitle = '',
  onClose,
  children,
  widthClass = 'max-w-xl',
}) {
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => {
      if (e.key === 'Escape' && onClose) onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-40 flex justify-end bg-[#202420]/45 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div className="fixed inset-0" onClick={onClose} aria-hidden="true" />
      <aside
        className={`relative z-10 flex h-full w-full ${widthClass} flex-col border-l border-[#1C201C]/15 bg-[#F8F8F5] shadow-2xl`}
      >
        <div className="flex items-start justify-between gap-3 border-b border-[#202420]/15 bg-white px-6 py-4">
          <div className="min-w-0">
            <h2 className="truncate font-heading text-base font-bold text-[#202420]">{title}</h2>
            {subtitle && <p className="mt-0.5 truncate text-xs text-[#5C635C]">{subtitle}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-[#202420]/15 bg-[#F7F7F2] p-1.5 text-[#4C524C] hover:bg-[#D5F24B] hover:text-[#202420]"
            aria-label="Close details drawer"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-6">{children}</div>
      </aside>
    </div>
  );
}
