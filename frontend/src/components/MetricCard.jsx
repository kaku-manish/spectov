export default function MetricCard({
  label,
  value,
  sublabel,
  icon: Icon,
  accent = 'cyan',
  muted = false,
}) {
  const accentStyles = {
    cyan: 'text-cyan-400 bg-cyan-500/10 border-cyan-500/20',
    blue: 'text-blue-400 bg-blue-500/10 border-blue-500/20',
    purple: 'text-purple-400 bg-purple-500/10 border-purple-500/20',
    emerald: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/25',
    forest: 'text-[#22c55e] bg-[#15803d]/15 border-[#15803d]/35',
    sage: 'text-[#84a98c] bg-[#84a98c]/15 border-[#84a98c]/35',
    terracotta: 'text-[#e07a5f] bg-[#c85a32]/15 border-[#c85a32]/35',
    amber: 'text-amber-400 bg-amber-500/10 border-amber-500/25',
    red: 'text-rose-400 bg-rose-500/10 border-rose-500/25',
  };

  return (
    <div className="rounded-xl border border-[#253247] bg-[#111d30] p-5 transition-colors hover:border-[#334663]">
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-1">
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
            {label}
          </p>
          <p
            className={`text-2xl font-semibold tracking-tight ${
              muted ? 'text-slate-300' : 'text-white'
            }`}
          >
            {value}
          </p>
        </div>
        {Icon && (
          <div
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border ${
              accentStyles[accent] || accentStyles.cyan
            }`}
          >
            <Icon className="h-5 w-5" aria-hidden="true" />
          </div>
        )}
      </div>
      {sublabel && <p className="mt-3 text-xs text-slate-500">{sublabel}</p>}
    </div>
  );
}
