import { useEffect, useState } from 'react';
import { NavLink } from 'react-router-dom';
import { PanelLeftClose, PanelLeftOpen, X } from 'lucide-react';
import BrandLogo from './BrandLogo';
import { NAV_GROUPS } from '../utils/navigation';
import { SERVICE_STATUS, getStatusTheme } from '../utils/formatters';

export default function Sidebar({
  mobileOpen,
  onCloseMobile,
  backendStatus,
  version,
  phaseLabel = 'Phase 8 • SNH-AI-03',
  conflictCount = 0,
}) {
  const [collapsed, setCollapsed] = useState(false);
  const statusTheme = getStatusTheme(backendStatus || SERVICE_STATUS.CHECKING);

  useEffect(() => {
    if (!mobileOpen) return undefined;
    const onKey = (e) => {
      if (e.key === 'Escape' && onCloseMobile) onCloseMobile();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [mobileOpen, onCloseMobile]);

  const widthClass = collapsed ? 'w-20' : 'w-68';

  const navContent = (
    <div className="flex h-full flex-col border-r border-[#1e2d45] bg-[#0b1324]">
      <div className="flex items-center justify-between border-b border-[#1e2d45] px-4 py-4">
        <div className={`min-w-0 ${collapsed ? 'mx-auto' : ''}`}>
          <BrandLogo size="sm" showSubtitle={!collapsed} />
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => setCollapsed((prev) => !prev)}
            className="hidden rounded-lg p-1.5 text-slate-400 hover:bg-[#172438] hover:text-white lg:inline-flex"
            aria-label={collapsed ? 'Expand sidebar navigation' : 'Collapse sidebar navigation'}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? (
              <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
            ) : (
              <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
            )}
          </button>
          <button
            type="button"
            onClick={onCloseMobile}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-[#172438] hover:text-white lg:hidden"
            aria-label="Close navigation menu"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </div>

      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4" aria-label="Main navigation">
        {NAV_GROUPS.map((group) => (
          <div key={group.id}>
            {!collapsed && (
              <p className="mb-1.5 px-3 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                {group.label}
              </p>
            )}
            <div className="space-y-1">
              {group.items.map((item) => {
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
                    onClick={onCloseMobile}
                    title={collapsed ? item.label : undefined}
                    className={({ isActive }) =>
                      `group flex items-center ${
                        collapsed ? 'justify-center px-2' : 'justify-between px-3'
                      } rounded-lg py-2 text-xs font-medium transition-colors ${
                        isActive
                          ? 'border border-cyan-500/35 bg-cyan-500/12 text-cyan-200 shadow-xs'
                          : 'border border-transparent text-slate-400 hover:bg-[#142035] hover:text-slate-100'
                      }`
                    }
                  >
                    <span className="flex min-w-0 items-center gap-2.5">
                      <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                      {!collapsed && <span className="truncate">{item.label}</span>}
                    </span>
                    {!collapsed && badgeText && (
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                          item.key === 'conflicts'
                            ? 'bg-amber-500/20 text-amber-300'
                            : 'bg-cyan-500/15 text-cyan-300'
                        }`}
                      >
                        {badgeText}
                      </span>
                    )}
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="border-t border-[#1e2d45] p-3">
        {collapsed ? (
          <div
            className="flex justify-center py-1"
            title={`Backend: ${backendStatus || SERVICE_STATUS.CHECKING}`}
          >
            <span className={`h-2.5 w-2.5 rounded-full ${statusTheme.dot}`} />
          </div>
        ) : (
          <div className="rounded-xl border border-[#253247] bg-[#111d30] p-3">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-medium text-slate-400">API Status</span>
              <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-slate-200">
                <span className={`h-2 w-2 rounded-full ${statusTheme.dot}`} />
                {backendStatus || SERVICE_STATUS.CHECKING}
              </span>
            </div>
            <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
              <span>v{version}</span>
              <span className="rounded bg-[#172438] px-2 py-0.5 text-[10px] text-cyan-300">
                {phaseLabel}
              </span>
            </div>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <>
      <aside className={`hidden shrink-0 transition-all duration-200 lg:block ${widthClass}`}>
        <div className={`fixed inset-y-0 left-0 z-30 transition-all duration-200 ${widthClass}`}>
          {navContent}
        </div>
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden" role="dialog" aria-modal="true">
          <div
            className="fixed inset-0 bg-black/70 backdrop-blur-xs"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-72 max-w-[85vw]">{navContent}</aside>
        </div>
      )}
    </>
  );
}
