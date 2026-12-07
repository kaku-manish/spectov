export default function GraphLegend() {
  const nodes = [
    { label: 'Entity', dot: 'bg-[#1C201C]' },
    { label: 'Current', dot: 'bg-emerald-500' },
    { label: 'Historical', dot: 'bg-slate-400' },
    { label: 'Conflict / Disputed', dot: 'bg-[#E76F51]' },
    { label: 'Decision / Context', dot: 'bg-[#625BF6]' },
    { label: 'Source', dot: 'bg-white border border-slate-400' },
  ];

  const edges = [
    { label: 'supersedes', tone: 'text-[#625BF6]' },
    { label: 'contradicts', tone: 'text-[#C84A2A]' },
    { label: 'depends on', tone: 'text-[#4338CA]' },
    { label: 'supports', tone: 'text-emerald-700' },
  ];

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] px-3.5 py-2.5 text-xs">
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
          Nodes
        </span>
        {nodes.map((n) => (
          <span key={n.label} className="inline-flex items-center gap-1.5 text-[#1C201C]">
            <span className={`h-2.5 w-2.5 rounded-full ${n.dot}`} aria-hidden="true" />
            <span>{n.label}</span>
          </span>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
          Relationships
        </span>
        {edges.map((e) => (
          <span
            key={e.label}
            className={`rounded-md border border-[#1C201C]/10 bg-white px-2 py-0.5 text-[11px] font-medium ${e.tone}`}
          >
            {e.label}
          </span>
        ))}
      </div>
    </div>
  );
}
