import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { AlertCircle, CheckCircle2, Loader2, Menu, RefreshCw, WifiOff, X } from 'lucide-react';
import BrandLogo from './BrandLogo';
import { PRIMARY_NAV_ITEMS } from '../utils/navigation';
import { SERVICE_STATUS } from '../utils/formatters';

function buildConnectivitySummary(services, backendStatus) {
  if (backendStatus === SERVICE_STATUS.CHECKING) {
    return {
      label: 'Checking',
      tone: 'border-[#625BF6]/25 bg-[#625BF6]/8 text-[#4338CA]',
      dot: 'bg-[#625BF6]',
      icon: Loader2,
      spin: true,
    };
  }
  if (backendStatus !== SERVICE_STATUS.CONNECTED) {
    return {
      label: 'Offline',
      tone: 'border-red-200 bg-red-50 text-red-800',
      dot: 'bg-red-500',
      icon: WifiOff,
      spin: false,
    };
  }

  const neo4jUp = services?.neo4j?.status === SERVICE_STATUS.CONNECTED;
  const geminiUp = services?.gemini?.status === SERVICE_STATUS.CONNECTED;
  const chromaUp = services?.chromadb?.status === SERVICE_STATUS.CONNECTED;

  if (neo4jUp && geminiUp && chromaUp) {
    return {
      label: 'All Systems Connected',
      shortLabel: 'Connected',
      tone: 'border-emerald-200 bg-emerald-50 text-emerald-800',
      dot: 'bg-emerald-500',
      icon: CheckCircle2,
      spin: false,
    };
  }

  return {
    label: 'Partial (Sandbox Ready)',
    shortLabel: 'Limited',
    tone: 'border-amber-200 bg-amber-50 text-amber-800',
    dot: 'bg-amber-500',
    icon: AlertCircle,
    spin: false,
  };
}

export default function TopNavbar({ systemState }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [statusPopoverOpen, setStatusPopoverOpen] = useState(false);
  const popoverRef = useRef(null);
  const location = useLocation();

  const services = systemState?.services || {};
  const backendStatus = services?.backend?.status || SERVICE_STATUS.CHECKING;
  const isChecking = Boolean(systemState?.isChecking);
  const summary = buildConnectivitySummary(services, backendStatus);

  useEffect(() => {
    setMobileOpen(false);
    setStatusPopoverOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'Escape') {
        setMobileOpen(false);
        setStatusPopoverOpen(false);
      }
    };
    const onClickOutside = (e) => {
      if (popoverRef.current && !popoverRef.current.contains(e.target)) {
        setStatusPopoverOpen(false);
      }
    };
    window.addEventListener('keydown', onKey);
    document.addEventListener('mousedown', onClickOutside);
    return () => {
      window.removeEventListener('keydown', onKey);
      document.removeEventListener('mousedown', onClickOutside);
    };
  }, []);

  const serviceList = [
    { key: 'backend', name: 'API Server', state: services.backend },
    { key: 'gemini', name: 'Gemini AI', state: services.gemini },
    { key: 'neo4j', name: 'Neo4j Graph', state: services.neo4j },
    { key: 'chromadb', name: 'ChromaDB Vector', state: services.chromadb },
    { key: 'embeddings', name: 'Embeddings', state: services.embeddings },
  ];

  return (
    <header className="sticky top-0 z-30 border-b border-[#1C201C]/10 bg-white/95 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6 lg:px-8">
        {/* Left: Mobile toggle + Logo */}
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[#1C201C]/15 bg-white text-[#1C201C] hover:bg-[#F2F2ED] lg:hidden"
            aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? (
              <X className="h-4 w-4" aria-hidden="true" />
            ) : (
              <Menu className="h-4 w-4" aria-hidden="true" />
            )}
          </button>

          <Link to="/" className="shrink-0 focus-visible:rounded-xl">
            <BrandLogo size="sm" />
          </Link>
        </div>

        {/* Center: Single-level navigation */}
        <nav
          aria-label="Primary Navigation"
          className="hidden items-center gap-1 lg:flex"
        >
          {PRIMARY_NAV_ITEMS.map((item) => {
            const isExplorerSubRoute =
              item.key === 'explorer' &&
              ['/explorer', '/graph', '/conflicts', '/timeline', '/decisions'].some((p) =>
                location.pathname.startsWith(p)
              );

            return (
              <NavLink
                key={item.key}
                to={item.path}
                end={item.path === '/'}
                className={({ isActive }) => {
                  const active = isActive || isExplorerSubRoute;
                  return `rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                    active
                      ? 'bg-[#625BF6]/10 font-semibold text-[#625BF6]'
                      : 'text-[#4B524B] hover:bg-[#F2F2ED] hover:text-[#1C201C]'
                  }`;
                }}
              >
                {item.label}
              </NavLink>
            );
          })}
        </nav>

        {/* Right: Compact system connectivity indicator */}
        <div className="relative" ref={popoverRef}>
          <button
            type="button"
            onClick={() => setStatusPopoverOpen((v) => !v)}
            aria-expanded={statusPopoverOpen}
            aria-label="System connectivity status"
            className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium transition hover:opacity-90 ${summary.tone}`}
          >
            <span
              className={`h-2 w-2 rounded-full ${summary.dot} ${
                summary.spin ? 'animate-pulse' : ''
              }`}
              aria-hidden="true"
            />
            <span className="hidden sm:inline">{summary.shortLabel || summary.label}</span>
            <span className="sm:hidden">
              {backendStatus === SERVICE_STATUS.CONNECTED ? 'Online' : summary.label}
            </span>
          </button>

          {statusPopoverOpen && (
            <div className="absolute right-0 mt-2 w-64 rounded-xl border border-[#1C201C]/12 bg-white p-3.5 shadow-lg">
              <div className="mb-2.5 flex items-center justify-between border-b border-[#1C201C]/10 pb-2">
                <span className="text-xs font-semibold text-[#1C201C]">
                  Service Connectivity
                </span>
                <button
                  type="button"
                  onClick={() => systemState?.refreshAll?.({ force: true })}
                  disabled={isChecking}
                  className="inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-medium text-[#625BF6] hover:bg-[#625BF6]/10 disabled:opacity-50"
                >
                  <RefreshCw className={`h-3 w-3 ${isChecking ? 'animate-spin' : ''}`} />
                  Refresh
                </button>
              </div>
              <ul className="space-y-2 text-xs">
                {serviceList.map((svc) => {
                  const st = svc.state?.status || SERVICE_STATUS.CHECKING;
                  const dotCls =
                    st === SERVICE_STATUS.CONNECTED
                      ? 'bg-emerald-500'
                      : st === SERVICE_STATUS.CHECKING
                      ? 'bg-[#625BF6] animate-pulse'
                      : 'bg-[#E76F51]';
                  const textCls =
                    st === SERVICE_STATUS.CONNECTED
                      ? 'text-emerald-700'
                      : st === SERVICE_STATUS.CHECKING
                      ? 'text-[#625BF6]'
                      : 'text-[#B93815]';

                  return (
                    <li key={svc.key} className="flex items-center justify-between gap-2">
                      <span className="text-[#4B524B]">{svc.name}</span>
                      <span className={`inline-flex items-center gap-1.5 font-medium ${textCls}`}>
                        <span className={`h-1.5 w-1.5 rounded-full ${dotCls}`} />
                        {st}
                      </span>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}
        </div>
      </div>

      {/* Mobile Navigation Drawer */}
      {mobileOpen && (
        <div className="border-t border-[#1C201C]/10 bg-white px-4 py-3 lg:hidden">
          <nav aria-label="Mobile Navigation" className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
            {PRIMARY_NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.key}
                  to={item.path}
                  end={item.path === '/'}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium ${
                      isActive
                        ? 'bg-[#625BF6]/10 font-semibold text-[#625BF6]'
                        : 'text-[#4B524B] hover:bg-[#F2F2ED] hover:text-[#1C201C]'
                    }`
                  }
                >
                  <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>
        </div>
      )}
    </header>
  );
}
