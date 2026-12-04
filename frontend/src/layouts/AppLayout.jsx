import { Outlet } from 'react-router-dom';
import TopNavbar from '../components/TopNavbar';
import { ToastProvider } from '../components/common/ToastContext';
import { SERVICE_STATUS } from '../utils/formatters';

export default function AppLayout({ systemState }) {
  const backendStatus =
    systemState?.services?.backend?.status || SERVICE_STATUS.CHECKING;
  const version = systemState?.health?.version || '0.1.0';
  const conflictCount =
    systemState?.dashboard?.counts?.open_conflicts ||
    systemState?.dashboard?.counts?.disputed_memories ||
    0;

  return (
    <ToastProvider>
      <div className="flex min-h-screen flex-col bg-transparent text-[#202420]">
        <TopNavbar
          backendStatus={backendStatus}
          conflictCount={conflictCount}
          version={version}
        />

        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <Outlet context={{ systemState }} />
        </main>

        <footer className="border-t border-[#202420]/10 bg-[#EFEFE8]/60 py-3">
          <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-2 px-4 font-mono text-[11px] text-[#5C635C] sm:px-6 lg:px-8">
            <span>MemoryMesh Neural Atlas · Problem Statement SNH-AI-03</span>
            <span>Porcelain Graph Topology · Read-Only Grounded QA</span>
          </div>
        </footer>
      </div>
    </ToastProvider>
  );
}
