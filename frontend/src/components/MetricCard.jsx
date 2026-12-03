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
    emerald: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20',
    amber: 'text-amber-400 bg-amber-500/10 border-amber-500/20',
  };

  return (
    <div className="rounded-xl border border-slate-800/80 bg-[#0b1120]/90 p-5 transition-colors hover:border-slate-700/80">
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
