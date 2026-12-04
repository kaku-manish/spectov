import { useState } from 'react';
import { Link, Outlet, useLocation } from 'react-router-dom';
import { ChevronRight, FlaskConical, Menu } from 'lucide-react';
import BrandLogo from '../components/BrandLogo';
import Sidebar from '../components/Sidebar';
import { ToastProvider } from '../components/common/ToastContext';
import { NAV_ITEMS } from '../utils/navigation';
import { SERVICE_STATUS } from '../utils/formatters';

export default function AppLayout({ systemState }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const backendStatus =
    systemState?.services?.backend?.status || SERVICE_STATUS.CHECKING;
  const version = systemState?.health?.version || '0.1.0';
  const conflictCount =
    systemState?.dashboard?.counts?.open_conflicts ||
    systemState?.dashboard?.counts?.disputed_memories ||
    0;

  const activeNav =
    NAV_ITEMS.find((item) =>
      item.path === '/'
        ? location.pathname === '/'
        : location.pathname.startsWith(item.path)
    ) || NAV_ITEMS[0];

  return (
    <ToastProvider>
      <div className="flex min-h-screen bg-[#080f1e] text-slate-100">
        <Sidebar
          mobileOpen={mobileOpen}
          onCloseMobile={() => setMobileOpen(false)}
          backendStatus={backendStatus}
          version={version}
          conflictCount={conflictCount}
        />

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="sticky top-0 z-20 flex items-center justify-between gap-3 border-b border-[#1e2d45] bg-[#080f1e]/95 px-4 py-3 backdrop-blur lg:px-8">
            <div className="flex min-w-0 items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                className="rounded-lg border border-[#253247] bg-[#111d30] p-2 text-slate-300 hover:border-cyan-500/40 hover:text-white lg:hidden"
                aria-label="Open navigation menu"
              >
                <Menu className="h-5 w-5" aria-hidden="true" />
              </button>
              <div className="lg:hidden">
                <BrandLogo size="sm" />
              </div>
              <nav
                aria-label="Breadcrumb"
                className="hidden items-center gap-1.5 text-xs text-slate-400 sm:flex"
              >
                <Link to="/" className="hover:text-cyan-300">
                  MemoryMesh
                </Link>
                <ChevronRight className="h-3.5 w-3.5 text-slate-600" aria-hidden="true" />
                <span className="font-medium text-slate-200">{activeNav.label}</span>
              </nav>
            </div>

            <div className="flex items-center gap-2.5">
              {location.pathname !== '/demo' && (
                <Link
                  to="/demo"
                  className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/35 bg-cyan-500/10 px-3 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-500/20"
                >
                  <FlaskConical className="h-3.5 w-3.5 text-cyan-400" aria-hidden="true" />
                  <span className="hidden sm:inline">Launch Live Demo</span>
                  <span className="sm:hidden">Demo</span>
                </Link>
              )}
              <Link
                to="/status"
                className="rounded-lg border border-[#253247] bg-[#111d30] px-2.5 py-1.5 text-[11px] font-medium text-slate-300 hover:border-slate-500"
              >
                {backendStatus}
              </Link>
            </div>
          </header>

          <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
            <Outlet context={{ systemState }} />
          </main>
        </div>
      </div>
    </ToastProvider>
  );
}
