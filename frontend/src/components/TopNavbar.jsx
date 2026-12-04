import { useEffect, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import {
  ChevronRight,
  FlaskConical,
  Menu,
  ShieldAlert,
  X,
} from 'lucide-react';
import BrandLogo from './BrandLogo';
import { NAV_GROUPS, NAV_ITEMS } from '../utils/navigation';
import { SERVICE_STATUS } from '../utils/formatters';

export default function TopNavbar({
  backendStatus,
  conflictCount = 0,
  version = '0.1.0',
}) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  const activeNav =
    NAV_ITEMS.find((item) =>
      item.path === '/'
        ? location.pathname === '/'
        : location.pathname.startsWith(item.path)
    ) || NAV_ITEMS[0];

  const activeGroup =
    NAV_GROUPS.find((grp) =>
      grp.items.some((item) => item.key === activeNav.key)
    ) || NAV_GROUPS[0];

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!mobileOpen) return undefined;
    const onKey = (e) => {
      if (e.key === 'Escape') setMobileOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [mobileOpen]);

  const statusTone =
    backendStatus === SERVICE_STATUS.CONNECTED
      ? 'border-[#202420]/30 bg-[#D5F24B] text-[#202420]'
      : backendStatus === SERVICE_STATUS.CHECKING
      ? 'border-[#625BF6]/35 bg-[#625BF6]/10 text-[#3F37C9]'
      : 'border-[#E76F51]/45 bg-[#E76F51]/14 text-[#9F361C]';

  return (
    <header className="sticky top-0 z-30 border-b border-[#202420]/15 bg-[#F7F7F2]/95 backdrop-blur-md">
      {/* Primary Neural Atlas Command Bar */}
      <div className="mx-auto flex max-w-[1440px] items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
        <div className="flex min-w-0 items-center gap-3">
          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-[#202420]/25 bg-white text-[#202420] hover:bg-[#EFEFE8] lg:hidden"
            aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? (
              <X className="h-4 w-4" aria-hidden="true" />
            ) : (
              <Menu className="h-4 w-4" aria-hidden="true" />
            )}
          </button>

          <Link to="/" className="min-w-0 shrink-0 focus-visible:rounded-xl">
            <BrandLogo size="sm" showSubtitle />
          </Link>
        </div>

        {/* Top-Level Contextual Zone Switchers (Desktop) */}
        <nav
          aria-label="Contextual Workspace Zones"
          className="hidden items-center gap-1 rounded-full border border-[#202420]/15 bg-[#EFEFE8] p-1 lg:flex"
        >
          {NAV_GROUPS.map((grp) => {
            const isGroupActive = grp.id === activeGroup.id;
            const leadItem = grp.items[0];
            return (
              <Link
                key={grp.id}
                to={leadItem.path}
                className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition-all ${
                  isGroupActive
                    ? 'border border-[#202420] bg-[#D5F24B] text-[#202420] shadow-[2px_2px_0px_0px_#202420]'
                    : 'border border-transparent text-[#4C524C] hover:bg-white/80 hover:text-[#202420]'
                }`}
              >
                {grp.shortLabel}
              </Link>
            );
          })}
        </nav>

        {/* Global Telemetry & Primary CTA Controls */}
        <div className="flex items-center gap-2">
          {conflictCount > 0 && (
            <Link
              to="/conflicts"
              className="hidden items-center gap-1.5 rounded-full border border-[#E76F51]/50 bg-[#E76F51]/15 px-3 py-1.5 font-mono text-[11px] font-semibold text-[#9F361C] hover:bg-[#E76F51]/25 sm:inline-flex"
            >
              <ShieldAlert className="h-3.5 w-3.5 text-[#E76F51]" aria-hidden="true" />
              <span>{conflictCount} Conflict{conflictCount === 1 ? '' : 's'}</span>
            </Link>
          )}

          {location.pathname !== '/demo' && (
            <Link
              to="/demo"
              className="atlas-pill-lime inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-bold"
            >
              <FlaskConical className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden sm:inline">Live Demo Lab</span>
              <span className="sm:hidden">Demo</span>
            </Link>
          )}

          <Link
            to="/status"
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 font-mono text-[11px] font-semibold transition-colors hover:opacity-90 ${statusTone}`}
            title={`MemoryMesh v${version} — System Status`}
          >
            <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" />
            <span>{backendStatus}</span>
          </Link>
        </div>
      </div>

      {/* Contextual Sub-Navigation Ribbon (Desktop & Tablet) */}
      <div className="hidden border-t border-[#202420]/10 bg-[#EFEFE8]/85 lg:block">
        <div className="mx-auto flex max-w-[1440px] items-center justify-between gap-4 px-4 py-2 sm:px-6 lg:px-8">
          <nav
            aria-label={`${activeGroup.label} routes`}
            className="flex flex-wrap items-center gap-1.5"
          >
            {activeGroup.items.map((item) => {
              const Icon = item.icon;
              const badgeText =
                item.key === 'conflicts' && conflictCount > 0
                  ? String(conflictCount)
                  : item.badge || null;

              return (
                <NavLink
                  key={item.key}
                  to={item.path}
                  end={item.path === '/'}
                  className={({ isActive }) =>
                    `inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-xs font-semibold transition-all ${
                      isActive
                        ? 'border border-[#202420]/30 bg-white text-[#202420] shadow-xs ring-2 ring-[#625BF6]/25'
                        : 'border border-transparent text-[#4C524C] hover:border-[#202420]/15 hover:bg-white/70 hover:text-[#202420]'
                    }`
                  }
                >
                  <Icon className="h-3.5 w-3.5 text-[#625BF6]" aria-hidden="true" />
                  <span>{item.label}</span>
                  {badgeText && (
                    <span
                      className={`rounded-full px-1.5 py-0.5 font-mono text-[10px] font-bold ${
                        item.key === 'conflicts'
                          ? 'bg-[#E76F51] text-white'
                          : 'bg-[#625BF6]/15 text-[#3F37C9]'
                      }`}
                    >
                      {badgeText}
                    </span>
                  )}
                </NavLink>
              );
            })}
          </nav>

          {/* Atlas Coordinate Breadcrumb */}
          <div className="hidden items-center gap-2 xl:flex">
            <nav
              aria-label="Breadcrumb"
              className="flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider text-[#5C635C]"
            >
              <Link to="/" className="hover:text-[#625BF6]">
                ATLAS
              </Link>
              <ChevronRight className="h-3 w-3 opacity-50" aria-hidden="true" />
              <span>{activeGroup.shortLabel}</span>
              <ChevronRight className="h-3 w-3 opacity-50" aria-hidden="true" />
              <span className="font-bold text-[#202420]">{activeNav.label}</span>
            </nav>
            <span className="rounded border border-[#202420]/15 bg-white px-2 py-0.5 font-mono text-[10px] text-[#5C635C]">
              v{version}
            </span>
          </div>
        </div>
      </div>

      {/* Responsive Mobile & Tablet Contextual Drawer */}
      {mobileOpen && (
        <div className="border-t border-[#202420]/15 bg-[#FFFFFF] px-4 py-4 shadow-lg lg:hidden">
          <div className="mx-auto max-w-[1440px] space-y-4">
            {NAV_GROUPS.map((group) => (
              <div key={group.id} className="space-y-1.5">
                <p className="font-mono text-[10px] font-bold uppercase tracking-widest text-[#6C726B]">
                  {group.label}
                </p>
                <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                  {group.items.map((item) => {
                    const Icon = item.icon;
                    return (
                      <NavLink
                        key={item.key}
                        to={item.path}
                        end={item.path === '/'}
                        onClick={() => setMobileOpen(false)}
                        className={({ isActive }) =>
                          `flex items-center justify-between rounded-xl border px-3 py-2 text-xs font-semibold ${
                            isActive
                              ? 'border-[#202420] bg-[#D5F24B] text-[#202420]'
                              : 'border-[#202420]/12 bg-[#F7F7F2] text-[#202420] hover:bg-[#EFEFE8]'
                          }`
                        }
                      >
                        <span className="flex items-center gap-2">
                          <Icon className="h-3.5 w-3.5 text-[#625BF6]" aria-hidden="true" />
                          <span>{item.label}</span>
                        </span>
                        {item.badge && (
                          <span className="rounded bg-[#625BF6]/12 px-1.5 py-0.5 font-mono text-[10px] text-[#3F37C9]">
                            {item.badge}
                          </span>
                        )}
                      </NavLink>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </header>
  );
}
