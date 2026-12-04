export default function BrandLogo({ size = 'md', showSubtitle = false }) {
  const dimensions = size === 'lg' ? 'h-12 w-12' : size === 'sm' ? 'h-9 w-9' : 'h-10 w-10';
  const titleSize = size === 'lg' ? 'text-2xl' : size === 'sm' ? 'text-base' : 'text-lg';

  return (
    <div className="flex items-center gap-3">
      <div
        className={`${dimensions} relative flex shrink-0 items-center justify-center rounded-xl border-2 border-[#202420] bg-[#202420] shadow-[2px_2px_0px_0px_#D5F24B]`}
      >
        <svg viewBox="0 0 64 64" fill="none" className="h-3/4 w-3/4" aria-hidden="true">
          <path
            d="M18 22L32 14L46 22V42L32 50L18 42V22Z"
            stroke="#F7F7F2"
            strokeWidth="2.8"
            strokeLinejoin="round"
          />
          <path
            d="M18 22L32 32L46 22M32 32V50"
            stroke="#D5F24B"
            strokeWidth="2.6"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <circle cx="32" cy="14" r="3.8" fill="#D5F24B" />
          <circle cx="18" cy="22" r="3.6" fill="#625BF6" />
          <circle cx="46" cy="22" r="3.6" fill="#E76F51" />
          <circle cx="32" cy="32" r="4.5" fill="#D5F24B" />
          <circle cx="18" cy="42" r="3.6" fill="#F7F7F2" />
          <circle cx="46" cy="42" r="3.6" fill="#625BF6" />
          <circle cx="32" cy="50" r="3.8" fill="#F7F7F2" />
        </svg>
      </div>

      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <span
            className={`${titleSize} font-heading font-bold tracking-tight text-[#202420]`}
          >
            Memory<span className="text-[#625BF6]">Mesh</span>
          </span>
          <span className="hidden rounded-md border border-[#202420]/25 bg-[#D5F24B] px-1.5 py-0.5 font-mono text-[9px] font-bold uppercase tracking-wider text-[#202420] sm:inline-block">
            ATLAS
          </span>
        </div>
        {showSubtitle && (
          <p className="truncate font-mono text-[10px] uppercase tracking-wider text-[#5C635C]">
            Neural Atlas · Conflict-Aware Memory
          </p>
        )}
      </div>
    </div>
  );
}
