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
        badge: 'bg-emerald-50 text-emerald-800 border-emerald-200 font-medium',
        dot: 'bg-emerald-600',
        ring: 'border-emerald-200',
        accentText: 'text-emerald-800',
        glow: '',
      };
    case SERVICE_STATUS.NOT_CONFIGURED:
      return {
        badge: 'bg-slate-100 text-slate-700 border-slate-200',
        dot: 'bg-slate-500',
        ring: 'border-slate-200',
        accentText: 'text-slate-700',
        glow: '',
      };
    case SERVICE_STATUS.CHECKING:
      return {
        badge: 'bg-[#625BF6]/10 text-[#4338CA] border-[#625BF6]/25',
        dot: 'bg-[#625BF6]',
        ring: 'border-[#625BF6]/25',
        accentText: 'text-[#625BF6]',
        glow: '',
      };
    case SERVICE_STATUS.DISCONNECTED:
    case SERVICE_STATUS.ERROR:
    default:
      return {
        badge: 'bg-orange-50 text-[#9F361C] border-[#E76F51]/40 font-medium',
        dot: 'bg-[#E76F51]',
        ring: 'border-[#E76F51]/35',
        accentText: 'text-[#C84A2A]',
        glow: '',
      };
  }
}

export function getMemoryStatusTheme(status) {
  switch (status) {
    case 'current':
      return {
        label: 'Current',
        badge: 'bg-emerald-50 text-emerald-800 border-emerald-200 font-medium',
        dot: 'bg-emerald-600',
        nodeBg: '#ECFDF5',
        nodeBorder: '#15803D',
        nodeText: '#065F46',
      };
    case 'historical':
      return {
        label: 'Historical',
        badge: 'bg-slate-100 text-slate-700 border-slate-200 font-medium',
        dot: 'bg-slate-500',
        nodeBg: '#F1F5F9',
        nodeBorder: '#64748B',
        nodeText: '#334155',
      };
    case 'disputed':
      return {
        label: 'Disputed',
        badge: 'bg-orange-50 text-[#9F361C] border-[#E76F51]/40 font-medium',
        dot: 'bg-[#E76F51]',
        nodeBg: '#FFF7ED',
        nodeBorder: '#E76F51',
        nodeText: '#9A3412',
      };
    case 'pending_review':
      return {
        label: 'Pending Review',
        badge: 'bg-amber-50 text-amber-800 border-amber-200 font-medium',
        dot: 'bg-amber-600',
        nodeBg: '#FFFBEB',
        nodeBorder: '#D97706',
        nodeText: '#92400E',
      };
    case 'scheduled':
      return {
        label: 'Scheduled',
        badge: 'bg-[#625BF6]/10 text-[#4338CA] border-[#625BF6]/25 font-medium',
        dot: 'bg-[#625BF6]',
        nodeBg: '#EEF2FF',
        nodeBorder: '#625BF6',
        nodeText: '#3730A3',
      };
    case 'rejected':
      return {
        label: 'Rejected',
        badge: 'bg-red-50 text-red-800 border-red-200 font-medium',
        dot: 'bg-red-600',
        nodeBg: '#FEF2F2',
        nodeBorder: '#DC2626',
        nodeText: '#991B1B',
      };
    case 'archived':
    default:
      return {
        label: 'Archived',
        badge: 'bg-slate-100 text-slate-600 border-slate-200 font-medium',
        dot: 'bg-slate-400',
        nodeBg: '#F8FAFC',
        nodeBorder: '#94A3B8',
        nodeText: '#475569',
      };
  }
}

export function getConflictStatusTheme(status) {
  switch (status) {
    case 'open':
      return 'bg-orange-50 text-[#9F361C] border-[#E76F51]/40 font-medium';
    case 'under_review':
      return 'bg-[#625BF6]/10 text-[#4338CA] border-[#625BF6]/25 font-medium';
    case 'resolved':
      return 'bg-emerald-50 text-emerald-800 border-emerald-200 font-medium';
    case 'dismissed':
    default:
      return 'bg-slate-100 text-slate-600 border-slate-200';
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
    return 'General';
  }
  return Object.entries(context)
    .map(([k, v]) => {
      const valStr = String(v);
      const formattedVal = valStr.charAt(0).toUpperCase() + valStr.slice(1);
      return k === 'environment' ? formattedVal : `${k}: ${formattedVal}`;
    })
    .join(' · ');
}

export function formatPropertyLabel(prop) {
  if (!prop) return '—';
  return String(prop)
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase());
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
