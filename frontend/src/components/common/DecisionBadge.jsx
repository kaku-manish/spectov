import { getDecisionStyle } from '../../utils/phase4Formatters';

export default function DecisionBadge({ action, size = 'md', showSummary = false }) {
  const normalized = String(action || 'FLAG').toUpperCase();
  const style = getDecisionStyle(normalized);
  const pad = size === 'sm' ? 'px-2 py-0.5 text-[11px]' : 'px-2.5 py-1 text-xs';

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border font-mono font-semibold uppercase tracking-wide ${pad} ${style.badgeClass}`}
    >
      <span>{normalized}</span>
      {showSummary && (
        <span className="font-sans font-normal normal-case tracking-normal opacity-90">
          · {style.summary}
        </span>
      )}
    </span>
  );
}
