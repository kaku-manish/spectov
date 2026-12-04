import { useEffect, useState } from 'react';
import { Search, X } from 'lucide-react';

export default function SearchInput({
  value = '',
  onChange,
  onDebouncedChange,
  debounceMs = 250,
  placeholder = 'Search...',
  ariaLabel = 'Search',
  className = '',
}) {
  const [local, setLocal] = useState(value);

  useEffect(() => {
    setLocal(value);
  }, [value]);

  useEffect(() => {
    if (!onDebouncedChange) return undefined;
    const handle = window.setTimeout(() => {
      onDebouncedChange(local);
    }, debounceMs);
    return () => window.clearTimeout(handle);
  }, [local, debounceMs, onDebouncedChange]);

  const handleInput = (next) => {
    setLocal(next);
    if (onChange) onChange(next);
  };

  return (
    <div className={`relative ${className}`}>
      <Search
        className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#6C726B]"
        aria-hidden="true"
      />
      <input
        type="text"
        value={local}
        onChange={(e) => handleInput(e.target.value)}
        placeholder={placeholder}
        aria-label={ariaLabel}
        className="w-full rounded-xl border border-[#202420]/20 bg-[#F7F7F2] py-2 pl-9 pr-8 text-xs text-[#202420] placeholder:text-[#6C726B] focus:border-[#625BF6] focus:bg-white focus:outline-none"
      />
      {local && (
        <button
          type="button"
          onClick={() => {
            handleInput('');
            if (onDebouncedChange) onDebouncedChange('');
          }}
          className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#5C635C] hover:text-[#202420]"
          aria-label="Clear search"
        >
          <X className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      )}
    </div>
  );
}
