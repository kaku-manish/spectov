export const SERVICE_STATUS = {
  CONNECTED: 'Connected',
  DISCONNECTED: 'Disconnected',
  NOT_CONFIGURED: 'Not Configured',
  CHECKING: 'Checking',
  ERROR: 'Error',
};

export function getStatusTheme(status) {
  switch (status) {
    case SERVICE_STATUS.CONNECTED:
      return {
        badge: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30',
        dot: 'bg-emerald-400',
        ring: 'border-emerald-500/20',
        accentText: 'text-emerald-400',
        glow: 'shadow-[0_0_24px_-12px_rgba(16,185,129,0.45)]',
      };
    case SERVICE_STATUS.NOT_CONFIGURED:
      return {
        badge: 'bg-amber-500/10 text-amber-300 border-amber-500/30',
        dot: 'bg-amber-400',
        ring: 'border-amber-500/20',
        accentText: 'text-amber-400',
        glow: 'shadow-[0_0_24px_-12px_rgba(245,158,11,0.35)]',
      };
    case SERVICE_STATUS.CHECKING:
      return {
        badge: 'bg-cyan-500/10 text-cyan-300 border-cyan-500/30',
        dot: 'bg-cyan-400',
        ring: 'border-cyan-500/25',
        accentText: 'text-cyan-400',
        glow: 'shadow-[0_0_24px_-12px_rgba(6,182,212,0.4)]',
      };
    case SERVICE_STATUS.DISCONNECTED:
      return {
        badge: 'bg-rose-500/10 text-rose-300 border-rose-500/30',
        dot: 'bg-rose-400',
        ring: 'border-rose-500/20',
        accentText: 'text-rose-400',
        glow: 'shadow-[0_0_24px_-12px_rgba(244,63,94,0.35)]',
      };
    case SERVICE_STATUS.ERROR:
    default:
      return {
        badge: 'bg-red-500/10 text-red-300 border-red-500/30',
        dot: 'bg-red-400',
        ring: 'border-red-500/20',
        accentText: 'text-red-400',
        glow: 'shadow-[0_0_24px_-12px_rgba(239,68,68,0.35)]',
      };
  }
}

export function getMemoryStatusTheme(status) {
  switch (status) {
    case 'current':
      return {
        label: 'Current',
        badge: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
        dot: 'bg-emerald-400',
        nodeBg: '#06281e',
        nodeBorder: '#10b981',
        nodeText: '#6ee7b7',
      };
    case 'historical':
      return {
        label: 'Historical',
        badge: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
        dot: 'bg-slate-400',
        nodeBg: '#161f2e',
        nodeBorder: '#64748b',
        nodeText: '#cbd5e1',
      };
    case 'disputed':
      return {
        label: 'Disputed',
        badge: 'bg-rose-500/15 text-rose-300 border-rose-500/35',
        dot: 'bg-rose-400',
        nodeBg: '#2b0b12',
        nodeBorder: '#ef4444',
        nodeText: '#fda4af',
      };
    case 'pending_review':
      return {
        label: 'Pending Review',
        badge: 'bg-amber-500/15 text-amber-300 border-amber-500/35',
        dot: 'bg-amber-400',
        nodeBg: '#2a1c06',
        nodeBorder: '#f59e0b',
        nodeText: '#fcd34d',
      };
    case 'scheduled':
      return {
        label: 'Scheduled',
        badge: 'bg-blue-500/15 text-blue-300 border-blue-500/35',
        dot: 'bg-blue-400',
        nodeBg: '#091e3a',
        nodeBorder: '#3b82f6',
        nodeText: '#93c5fd',
      };
    case 'rejected':
      return {
        label: 'Rejected',
        badge: 'bg-red-950/60 text-red-300 border-red-800/60',
        dot: 'bg-red-500',
        nodeBg: '#25090d',
        nodeBorder: '#b91c1c',
        nodeText: '#fca5a5',
      };
    case 'archived':
    default:
      return {
        label: 'Archived',
        badge: 'bg-slate-800/70 text-slate-400 border-slate-700/80',
        dot: 'bg-slate-500',
        nodeBg: '#0f172a',
        nodeBorder: '#475569',
        nodeText: '#94a3b8',
      };
  }
}

export function getConflictStatusTheme(status) {
  switch (status) {
    case 'open':
      return 'bg-rose-500/15 text-rose-300 border-rose-500/30';
    case 'under_review':
      return 'bg-amber-500/15 text-amber-300 border-amber-500/30';
    case 'resolved':
      return 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30';
    case 'dismissed':
    default:
      return 'bg-slate-700/40 text-slate-300 border-slate-600/40';
  }
}

export function formatLatency(latencyMs) {
  if (latencyMs === null || latencyMs === undefined || Number.isNaN(latencyMs)) {
    return '—';
  }
  const value = Number(latencyMs);
  if (value < 10) {
    return `${value.toFixed(2)} ms`;
  }
  return `${Math.round(value)} ms`;
}

export function formatTimestamp(isoString) {
  if (!isoString) {
    return 'Not checked yet';
  }
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) {
    return String(isoString);
  }
  return parsed.toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

export function formatDateTime(isoString) {
  if (!isoString) {
    return '—';
  }
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) {
    return String(isoString);
  }
  return parsed.toLocaleString([], {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatContextSummary(context) {
  if (!context || typeof context !== 'object' || Object.keys(context).length === 0) {
    return 'global';
  }
  return Object.entries(context)
    .map(([k, v]) => `${k}: ${v}`)
    .join(' · ');
}

export function sanitizeClientError(error, fallbackMessage) {
  if (!error) {
    return fallbackMessage;
  }
  const detail = error.response?.data?.detail;
  if (typeof detail === 'string' && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const messages = detail
      .map((item) => item?.msg || item?.message)
      .filter(Boolean);
    if (messages.length > 0) {
      return messages.join('; ');
    }
  }
  if (error.response?.data?.error && typeof error.response.data.error === 'string') {
    return error.response.data.error;
  }
  if (error.code === 'ECONNABORTED') {
    return 'Connection timed out before the server responded.';
  }
  if (!error.response) {
    return fallbackMessage;
  }
  return `Server responded with status ${error.response.status}.`;
}
