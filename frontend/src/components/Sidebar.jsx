import { NavLink } from 'react-router-dom';
import { X } from 'lucide-react';
import BrandLogo from './BrandLogo';
import { NAV_ITEMS } from '../utils/navigation';
import { SERVICE_STATUS, getStatusTheme } from '../utils/formatters';

export default function Sidebar({
  mobileOpen,
  onCloseMobile,
  backendStatus = SERVICE_STATUS.CHECKING,
  version = '0.1.0',
}) {
  const statusTheme = getStatusTheme(backendStatus);

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/70 backdrop-blur-xs lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col border-r border-slate-800/80 bg-[#080d1a] transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between border-b border-slate-800/80 px-5 py-4">
          <BrandLogo size="md" showSubtitle />
          <button
            type="button"
            onClick={onCloseMobile}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800/70 hover:text-white lg:hidden"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="px-4 pt-4 pb-2">
          <div className="flex items-center justify-between rounded-lg border border-slate-800/70 bg-slate-900/60 px-3 py-2 text-[11px] text-slate-400">
            <span className="font-mono text-cyan-300">SNH-AI-03</span>
            <span className="rounded bg-purple-500/15 px-1.5 py-0.5 font-medium text-purple-300">
              Phase 3.1
            </span>
          </div>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-2" aria-label="Primary Navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.key}
                to={item.path}
                end={item.path === '/'}
                onClick={onCloseMobile}
                className={({ isActive }) =>
                  `group flex items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                    isActive
                      ? 'border border-cyan-500/30 bg-gradient-to-r from-cyan-500/15 via-blue-500/10 to-transparent text-white shadow-xs'
                      : 'border border-transparent text-slate-400 hover:bg-slate-900/80 hover:text-slate-100'
                  }`
                }
              >
                {({ isActive }) => (
                  <>
                    <span className="flex items-center gap-3">
                      <Icon
                        className={`h-4 w-4 shrink-0 transition-colors ${
                          isActive
                            ? 'text-cyan-400'
                            : 'text-slate-500 group-hover:text-slate-300'
                        }`}
                        aria-hidden="true"
                      />
                      <span>{item.label}</span>
                    </span>
                    {!item.implemented && (
                      <span className="rounded bg-slate-800/90 px-1.5 py-0.5 text-[10px] font-medium text-slate-400">
                        Soon
                      </span>
                    )}
                  </>
                )}
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-slate-800/80 p-4">
          <div className="rounded-xl border border-slate-800/80 bg-slate-900/50 p-3">
            <div className="flex items-center justify-between text-xs">
              <span className="text-slate-400">API Backend</span>
              <span className={`inline-flex items-center gap-1.5 font-medium ${statusTheme.accentText}`}>
                <span className={`h-2 w-2 rounded-full ${statusTheme.dot}`} />
                {backendStatus}
              </span>
            </div>
            <div className="mt-2 flex items-center justify-between border-t border-slate-800/80 pt-2 text-[11px] text-slate-500">
              <span>Version</span>
              <span className="font-mono text-slate-300">v{version}</span>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}
