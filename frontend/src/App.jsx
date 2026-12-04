import { Suspense, lazy } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import AppLayout from './layouts/AppLayout';
import { useSystemStatus } from './hooks/useSystemStatus';

const DashboardPage = lazy(() => import('./pages/DashboardPage'));
const AskMemoryMeshPage = lazy(() => import('./pages/AskMemoryMeshPage'));
const AddMemoryPage = lazy(() => import('./pages/AddMemoryPage'));
const MemoryExplorerPage = lazy(() => import('./pages/MemoryExplorerPage'));
const MemoryGraphPage = lazy(() => import('./pages/MemoryGraphPage'));
const ConflictCenterPage = lazy(() => import('./pages/ConflictCenterPage'));
const MemoryTimelinePage = lazy(() => import('./pages/MemoryTimelinePage'));
const DecisionHistoryPage = lazy(() => import('./pages/DecisionHistoryPage'));
const LiveDemoPage = lazy(() => import('./pages/LiveDemoPage'));
const EvaluationPage = lazy(() => import('./pages/EvaluationPage'));
const SystemStatusPage = lazy(() => import('./pages/SystemStatusPage'));
const SettingsPage = lazy(() => import('./pages/SettingsPage'));

function RouteLoader() {
  return (
    <div className="flex min-h-[320px] items-center justify-center rounded-2xl border border-[#253247] bg-[#111d30] p-8 text-sm text-slate-400">
      Loading workspace module...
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
          <Route path="/ask" element={<AskMemoryMeshPage />} />
          <Route path="/add-memory" element={<AddMemoryPage systemState={systemState} />} />
          <Route path="/explorer" element={<MemoryExplorerPage systemState={systemState} />} />
          <Route path="/graph" element={<MemoryGraphPage systemState={systemState} />} />
          <Route path="/conflicts" element={<ConflictCenterPage systemState={systemState} />} />
          <Route path="/timeline" element={<MemoryTimelinePage />} />
          <Route path="/decisions" element={<DecisionHistoryPage />} />
          <Route path="/demo" element={<LiveDemoPage />} />
          <Route path="/evaluation" element={<EvaluationPage />} />
          <Route path="/status" element={<SystemStatusPage systemState={systemState} />} />
          <Route path="/settings" element={<SettingsPage systemState={systemState} />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
