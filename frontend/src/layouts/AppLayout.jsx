import { useState } from 'react';
import { Outlet } from 'react-router-dom';
import { Menu } from 'lucide-react';
import BrandLogo from '../components/BrandLogo';
import Sidebar from '../components/Sidebar';
import { SERVICE_STATUS } from '../utils/formatters';

export default function AppLayout({ systemState }) {
  const [mobileOpen, setMobileOpen] = useState(false);

  const backendStatus =
    systemState?.services?.backend?.status || SERVICE_STATUS.CHECKING;
  const version = systemState?.health?.version || '0.1.0';

  return (
    <div className="flex min-h-screen bg-[#060913] text-slate-100">
      <Sidebar
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
        backendStatus={backendStatus}
        version={version}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-800/80 bg-[#080d1a]/90 px-4 py-3 backdrop-blur-md lg:hidden">
          <BrandLogo size="sm" />
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="rounded-lg border border-slate-800 bg-slate-900/90 p-2 text-slate-300 hover:border-slate-700 hover:text-white"
            aria-label="Open navigation menu"
          >
            <Menu className="h-5 w-5" />
          </button>
        </header>

        <main className="flex-1 overflow-y-auto">
          <div className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
