const DECISION_STYLES = {
  ADD: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35',
  UPDATE: 'bg-blue-500/15 text-blue-300 border-blue-500/35',
  MERGE: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/35',
  COEXIST: 'bg-purple-500/15 text-purple-300 border-purple-500/35',
  REPLACE: 'bg-rose-500/15 text-rose-300 border-rose-500/35',
  REJECT: 'bg-red-500/20 text-red-300 border-red-500/40',
  DISPUTE: 'bg-amber-500/15 text-amber-300 border-amber-500/35',
  FLAG: 'bg-slate-500/20 text-slate-200 border-slate-400/35',
};

export default function DecisionBadge({ action, size = 'md' }) {
  const normalized = String(action || 'FLAG').toUpperCase();
  const tone = DECISION_STYLES[normalized] || DECISION_STYLES.FLAG;
  const pad = size === 'sm' ? 'px-2 py-0.5 text-[11px]' : 'px-2.5 py-1 text-xs';

  return (
    <span
      className={`inline-flex items-center rounded-md border font-mono font-semibold uppercase tracking-wide ${pad} ${tone}`}
    >
      {normalized}
    </span>
  );
}
