export default function MetricCard({
  label,
  value,
  sublabel,
  icon: Icon,
  accent = 'lime',
  muted = false,
}) {
  const accentStyles = {
    lime: 'text-[#202420] bg-[#D5F24B] border-[#202420]',
    cyan: 'text-[#202420] bg-[#D5F24B] border-[#202420]',
    indigo: 'text-white bg-[#625BF6] border-[#202420]',
    purple: 'text-white bg-[#625BF6] border-[#202420]',
    blue: 'text-[#3F37C9] bg-[#625BF6]/12 border-[#625BF6]/40',
    emerald: 'text-[#14532D] bg-[#D5F24B]/65 border-[#202420]/30',
    forest: 'text-[#14532D] bg-[#D5F24B]/70 border-[#202420]/30',
    sage: 'text-[#202420] bg-[#EFEFE8] border-[#202420]/25',
    terracotta: 'text-white bg-[#E76F51] border-[#202420]',
    amber: 'text-[#78350F] bg-[#FDE68A] border-[#D97706]/45',
    red: 'text-white bg-[#E76F51] border-[#202420]',
  };

  return (
    <div className="atlas-card p-5 transition-all hover:-translate-y-0.5 hover:border-[#202420]/40 hover:shadow-[3px_3px_0px_0px_rgba(32,36,32,0.12)]">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 space-y-1.5">
          <p className="font-mono text-[10px] font-semibold uppercase tracking-widest text-[#5C635C]">
            {label}
          </p>
          <p
            className={`font-heading text-2xl font-bold tracking-tight ${
              muted ? 'text-[#4C524C]' : 'text-[#202420]'
            }`}
          >
            {value}
          </p>
        </div>
        {Icon && (
          <div
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border ${
              accentStyles[accent] || accentStyles.lime
            }`}
          >
            <Icon className="h-5 w-5" aria-hidden="true" />
          </div>
        )}
      </div>
      {sublabel && (
        <p className="mt-3 border-t border-[#202420]/8 pt-2.5 text-xs text-[#5C635C]">
          {sublabel}
        </p>
      )}
    </div>
  );
}
