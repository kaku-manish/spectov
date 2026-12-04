export default function GraphLegend() {
  const nodes = [
    { label: 'Entity', dot: 'bg-[#202420]' },
    { label: 'Current Memory', dot: 'bg-[#D5F24B] border border-[#202420]' },
    { label: 'Historical Memory', dot: 'bg-[#94A3B8]' },
    { label: 'Disputed / Conflict', dot: 'bg-[#E76F51]' },
    { label: 'Decision / AI', dot: 'bg-[#625BF6]' },
    { label: 'Source', dot: 'bg-white border border-[#202420]' },
  ];

  const edges = [
    { label: 'HAS_MEMORY', tone: 'text-[#202420]' },
    { label: 'SUPERSEDES', tone: 'text-[#625BF6]' },
    { label: 'CONTRADICTS', tone: 'text-[#C84A2A]' },
    { label: 'SUPPORTS', tone: 'text-[#15803D]' },
    { label: 'DEPENDS_ON', tone: 'text-[#3F37C9]' },
    { label: 'VALID_IN / DERIVED_FROM', tone: 'text-[#4C524C]' },
  ];

  return (
    <div className="atlas-card flex flex-wrap items-center justify-between gap-4 px-4 py-3 text-xs">
      <div className="flex flex-wrap items-center gap-3">
        <span className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
          Nodes:
        </span>
        {nodes.map((n) => (
          <span key={n.label} className="inline-flex items-center gap-1.5 font-medium text-[#202420]">
            <span className={`h-2.5 w-2.5 rounded-full ${n.dot}`} aria-hidden="true" />
            <span>{n.label}</span>
          </span>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
          Edges:
        </span>
        {edges.map((e) => (
          <span
            key={e.label}
            className={`rounded-md border border-[#202420]/15 bg-[#F7F7F2] px-2 py-0.5 font-mono text-[10px] font-semibold ${e.tone}`}
          >
            {e.label}
          </span>
        ))}
      </div>
    </div>
  );
}
