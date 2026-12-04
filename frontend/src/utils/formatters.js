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
        badge: 'bg-[#D5F24B] text-[#202420] border-[#202420]/35 font-semibold',
        dot: 'bg-[#202420]',
        ring: 'border-[#202420]/20',
        accentText: 'text-[#202420]',
        glow: 'shadow-[3px_3px_0px_0px_rgba(32,36,32,0.14)]',
      };
    case SERVICE_STATUS.NOT_CONFIGURED:
      return {
        badge: 'bg-[#EFEFE8] text-[#4C524C] border-[#202420]/25',
        dot: 'bg-[#6C726B]',
        ring: 'border-[#202420]/20',
        accentText: 'text-[#4C524C]',
        glow: 'shadow-xs',
      };
    case SERVICE_STATUS.CHECKING:
      return {
        badge: 'bg-[#625BF6]/12 text-[#4338CA] border-[#625BF6]/35',
        dot: 'bg-[#625BF6]',
        ring: 'border-[#625BF6]/25',
        accentText: 'text-[#625BF6]',
        glow: 'shadow-xs',
      };
    case SERVICE_STATUS.DISCONNECTED:
    case SERVICE_STATUS.ERROR:
    default:
      return {
        badge: 'bg-[#E76F51]/14 text-[#A93B1F] border-[#E76F51]/45 font-semibold',
        dot: 'bg-[#E76F51]',
        ring: 'border-[#E76F51]/35',
        accentText: 'text-[#C84A2A]',
        glow: 'shadow-[3px_3px_0px_0px_rgba(231,111,81,0.18)]',
      };
  }
}

export function getMemoryStatusTheme(status) {
  switch (status) {
    case 'current':
      return {
        label: 'Current',
        badge: 'bg-[#D5F24B]/80 text-[#202420] border-[#202420]/30 font-semibold',
        dot: 'bg-[#202420]',
        nodeBg: '#F4FBE0',
        nodeBorder: '#202420',
        nodeText: '#202420',
      };
    case 'historical':
      return {
        label: 'Historical',
        badge: 'bg-[#EFEFE8] text-[#4C524C] border-[#202420]/25',
        dot: 'bg-[#6C726B]',
        nodeBg: '#EFEFE8',
        nodeBorder: '#5C635C',
        nodeText: '#202420',
      };
    case 'disputed':
      return {
        label: 'Disputed',
        badge: 'bg-[#E76F51]/16 text-[#9F361C] border-[#E76F51]/45 font-semibold',
        dot: 'bg-[#E76F51]',
        nodeBg: '#FDF0EC',
        nodeBorder: '#E76F51',
        nodeText: '#8C2D15',
      };
    case 'pending_review':
      return {
        label: 'Pending Review',
        badge: 'bg-[#FDE68A]/70 text-[#78350F] border-[#D97706]/40 font-semibold',
        dot: 'bg-[#D97706]',
        nodeBg: '#FEF7DF',
        nodeBorder: '#D97706',
        nodeText: '#78350F',
      };
    case 'scheduled':
      return {
        label: 'Scheduled',
        badge: 'bg-[#625BF6]/12 text-[#3F37C9] border-[#625BF6]/35 font-semibold',
        dot: 'bg-[#625BF6]',
        nodeBg: '#EEF0FF',
        nodeBorder: '#625BF6',
        nodeText: '#2E27A6',
      };
    case 'rejected':
      return {
        label: 'Rejected',
        badge: 'bg-[#E76F51]/22 text-[#8C2D15] border-[#E76F51]/55 font-semibold',
        dot: 'bg-[#C84A2A]',
        nodeBg: '#FCE7E1',
        nodeBorder: '#C84A2A',
        nodeText: '#7C2410',
      };
    case 'archived':
    default:
      return {
        label: 'Archived',
        badge: 'bg-[#E6E6DE] text-[#5C635C] border-[#202420]/20',
        dot: 'bg-[#6C726B]',
        nodeBg: '#E6E6DE',
        nodeBorder: '#717871',
        nodeText: '#4C524C',
      };
  }
}

export function getConflictStatusTheme(status) {
  switch (status) {
    case 'open':
      return 'bg-[#E76F51]/16 text-[#9F361C] border-[#E76F51]/45 font-semibold';
    case 'under_review':
      return 'bg-[#625BF6]/12 text-[#3F37C9] border-[#625BF6]/35 font-semibold';
    case 'resolved':
      return 'bg-[#D5F24B]/80 text-[#202420] border-[#202420]/30 font-semibold';
    case 'dismissed':
    default:
      return 'bg-[#E6E6DE] text-[#4C524C] border-[#202420]/20';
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
