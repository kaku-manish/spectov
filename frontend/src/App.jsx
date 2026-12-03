import { Suspense, lazy } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { useSystemStatus } from './hooks/useSystemStatus';
import AppLayout from './layouts/AppLayout';

const DashboardPage = lazy(() => import('./pages/DashboardPage'));
const AddMemoryPage = lazy(() => import('./pages/AddMemoryPage'));
const MemoryExplorerPage = lazy(() => import('./pages/MemoryExplorerPage'));
const MemoryGraphPage = lazy(() => import('./pages/MemoryGraphPage'));
const ConflictCenterPage = lazy(() => import('./pages/ConflictCenterPage'));
const MemoryTimelinePage = lazy(() => import('./pages/MemoryTimelinePage'));
const PlaceholderPage = lazy(() => import('./pages/PlaceholderPage'));
const SettingsPage = lazy(() => import('./pages/SettingsPage'));
const SystemStatusPage = lazy(() => import('./pages/SystemStatusPage'));

function RouteLoader() {
  return (
    <div className="flex min-h-[260px] items-center justify-center rounded-2xl border border-slate-800/80 bg-[#0b1120]/90 p-8 text-sm text-slate-400">
      Loading MemoryMesh view...
    </div>
  );
}

export default function App() {
  const systemState = useSystemStatus();

  return (
    <Suspense fallback={<RouteLoader />}>
      <Routes>
        <Route element={<AppLayout systemState={systemState} />}>
          <Route path="/" element={<DashboardPage systemState={systemState} />} />
          <Route path="/add-memory" element={<AddMemoryPage systemState={systemState} />} />
          <Route path="/explorer" element={<MemoryExplorerPage systemState={systemState} />} />
          <Route path="/graph" element={<MemoryGraphPage systemState={systemState} />} />
          <Route path="/conflicts" element={<ConflictCenterPage systemState={systemState} />} />
          <Route path="/timeline" element={<MemoryTimelinePage />} />
          <Route path="/ask" element={<PlaceholderPage pageKey="ask" />} />
          <Route path="/status" element={<SystemStatusPage systemState={systemState} />} />
          <Route path="/settings" element={<SettingsPage systemState={systemState} />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
