export default function BrandLogo({ size = 'md', showSubtitle = false }) {
  const dimensions = size === 'lg' ? 'h-12 w-12' : size === 'sm' ? 'h-8 w-8' : 'h-10 w-10';
  const titleSize = size === 'lg' ? 'text-2xl' : size === 'sm' ? 'text-base' : 'text-lg';

  return (
    <div className="flex items-center gap-3">
      <div
        className={`${dimensions} relative flex shrink-0 items-center justify-center rounded-xl border border-cyan-500/25 bg-gradient-to-br from-slate-900 via-[#0d172c] to-slate-950 shadow-[0_0_24px_-8px_rgba(34,211,238,0.45)]`}
      >
        <svg
          viewBox="0 0 64 64"
          fill="none"
          className="h-3/4 w-3/4"
          aria-hidden="true"
        >
          <path
            d="M18 22L32 14L46 22V42L32 50L18 42V22Z"
            stroke="url(#mmLogoGrad)"
            strokeWidth="3"
            strokeLinejoin="round"
          />
          <path
            d="M18 22L32 32L46 22M32 32V50"
            stroke="#38BDF8"
            strokeWidth="2.4"
            strokeLinecap="round"
            strokeLinejoin="round"
            opacity="0.9"
          />
          <circle cx="32" cy="14" r="3.6" fill="#22D3EE" />
          <circle cx="18" cy="22" r="3.6" fill="#3B82F6" />
          <circle cx="46" cy="22" r="3.6" fill="#8B5CF6" />
          <circle cx="32" cy="32" r="4.2" fill="#22D3EE" />
          <circle cx="18" cy="42" r="3.6" fill="#3B82F6" />
          <circle cx="46" cy="42" r="3.6" fill="#8B5CF6" />
          <circle cx="32" cy="50" r="3.6" fill="#38BDF8" />
          <defs>
            <linearGradient
              id="mmLogoGrad"
              x1="18"
              y1="14"
              x2="46"
              y2="50"
              gradientUnits="userSpaceOnUse"
            >
              <stop stopColor="#22D3EE" />
              <stop offset="0.5" stopColor="#3B82F6" />
              <stop offset="1" stopColor="#8B5CF6" />
            </linearGradient>
          </defs>
        </svg>
      </div>

      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <span className={`${titleSize} font-semibold tracking-tight text-white`}>
            Memory<span className="bg-gradient-to-r from-cyan-400 to-blue-400 bg-clip-text text-transparent">Mesh</span>
          </span>
        </div>
        {showSubtitle && (
          <p className="truncate text-xs text-slate-400">
            Conflict-Aware Long-Term AI Memory
          </p>
        )}
      </div>
    </div>
  );
}
