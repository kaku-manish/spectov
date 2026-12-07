import { Suspense, lazy } from 'react';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import AppLayout from './layouts/AppLayout';
import { useSystemStatus } from './hooks/useSystemStatus';

const DashboardPage = lazy(() => import('./pages/DashboardPage'));
const LiveDemoPage = lazy(() => import('./pages/LiveDemoPage'));
const AddMemoryPage = lazy(() => import('./pages/AddMemoryPage'));
const AskMemoryMeshPage = lazy(() => import('./pages/AskMemoryMeshPage'));
const MemoryExplorerPage = lazy(() => import('./pages/MemoryExplorerPage'));
const EvaluationPage = lazy(() => import('./pages/EvaluationPage'));

function RouteLoader() {
  return (
    <div className="mm-card flex min-h-[300px] items-center justify-center p-8 text-sm font-medium text-[#6B726B]">
      Loading...
    </div>
  );
}

function ExplorerTabRedirect({ tab }) {
  const location = useLocation();
  const params = new URLSearchParams(location.search);
  params.set('tab', tab);
  return <Navigate to={`/explorer?${params.toString()}`} replace />;
}

export default function App() {
  const systemState = useSystemStatus();

  return (
    <Suspense fallback={<RouteLoader />}>
      <Routes>
        <Route element={<AppLayout systemState={systemState} />}>
          <Route path="/" element={<DashboardPage systemState={systemState} />} />
          <Route path="/demo" element={<LiveDemoPage />} />
          <Route path="/add-memory" element={<AddMemoryPage systemState={systemState} />} />
          <Route path="/ask" element={<AskMemoryMeshPage />} />
          <Route path="/explorer" element={<MemoryExplorerPage systemState={systemState} />} />
          <Route path="/evaluation" element={<EvaluationPage />} />

          {/* Redirect consolidated explorer views cleanly */}
          <Route path="/conflicts" element={<ExplorerTabRedirect tab="conflicts" />} />
          <Route path="/decisions" element={<ExplorerTabRedirect tab="decisions" />} />
          <Route path="/graph" element={<ExplorerTabRedirect tab="graph" />} />
          <Route path="/timeline" element={<Navigate to="/explorer" replace />} />

          {/* Remove System/Settings routes from reviewer-facing UI */}
          <Route path="/status" element={<Navigate to="/" replace />} />
          <Route path="/settings" element={<Navigate to="/" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
