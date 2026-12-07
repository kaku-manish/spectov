export default function BrandLogo({ size = 'md' }) {
  const dimensions = size === 'lg' ? 'h-11 w-11' : size === 'sm' ? 'h-8 w-8' : 'h-9 w-9';
  const titleSize = size === 'lg' ? 'text-2xl' : size === 'sm' ? 'text-base' : 'text-lg';

  return (
    <div className="flex items-center gap-2.5">
      <div
        className={`${dimensions} relative flex shrink-0 items-center justify-center rounded-xl bg-[#1C201C] shadow-xs ring-1 ring-[#1C201C]/10`}
      >
        <svg viewBox="0 0 64 64" fill="none" className="h-3/4 w-3/4" aria-hidden="true">
          <path
            d="M18 22L32 14L46 22V42L32 50L18 42V22Z"
            stroke="#F8F8F5"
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
          <circle cx="18" cy="42" r="3.6" fill="#F8F8F5" />
          <circle cx="46" cy="42" r="3.6" fill="#625BF6" />
          <circle cx="32" cy="50" r="3.8" fill="#F8F8F5" />
        </svg>
      </div>

      <span className={`${titleSize} font-heading font-bold tracking-tight text-[#1C201C]`}>
        Memory<span className="text-[#625BF6]">Mesh</span>
      </span>
    </div>
  );
}
