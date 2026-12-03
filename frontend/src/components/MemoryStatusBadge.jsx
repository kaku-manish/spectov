import { getMemoryStatusTheme } from '../utils/formatters';

export default function MemoryStatusBadge({ status, size = 'md' }) {
  const theme = getMemoryStatusTheme(status);
  const padding = size === 'sm' ? 'px-2 py-0.5 text-[11px]' : 'px-2.5 py-1 text-xs';

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-medium ${padding} ${theme.badge}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${theme.dot}`} aria-hidden="true" />
      <span>{theme.label}</span>
    </span>
  );
}
