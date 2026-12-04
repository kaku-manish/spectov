export default function GraphLegend() {
  const nodes = [
    { label: 'Entity', dot: 'bg-cyan-400' },
    { label: 'Current Memory', dot: 'bg-emerald-400' },
    { label: 'Historical Memory', dot: 'bg-blue-400' },
    { label: 'Disputed / Conflict', dot: 'bg-amber-400' },
    { label: 'Decision', dot: 'bg-purple-400' },
    { label: 'Source', dot: 'bg-slate-400' },
  ];

  const edges = [
    { label: 'HAS_MEMORY', tone: 'text-slate-300' },
    { label: 'SUPERSEDES', tone: 'text-blue-300' },
    { label: 'CONTRADICTS', tone: 'text-rose-300' },
    { label: 'SUPPORTS', tone: 'text-emerald-300' },
    { label: 'DEPENDS_ON', tone: 'text-purple-300' },
    { label: 'VALID_IN / DERIVED_FROM', tone: 'text-cyan-300' },
  ];

  return (
    <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[#253247] bg-[#111d30] px-4 py-3 text-xs">
      <div className="flex flex-wrap items-center gap-3">
        <span className="font-semibold uppercase tracking-wider text-slate-400">Nodes:</span>
        {nodes.map((n) => (
          <span key={n.label} className="inline-flex items-center gap-1.5 text-slate-300">
            <span className={`h-2.5 w-2.5 rounded-full ${n.dot}`} aria-hidden="true" />
            <span>{n.label}</span>
          </span>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold uppercase tracking-wider text-slate-400">Edges:</span>
        {edges.map((e) => (
          <span
            key={e.label}
            className={`rounded border border-[#253247] bg-[#080f1e] px-2 py-0.5 font-mono text-[11px] ${e.tone}`}
          >
            {e.label}
          </span>
        ))}
      </div>
    </div>
  );
}
