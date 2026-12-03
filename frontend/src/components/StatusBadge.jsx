import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Loader2,
  WifiOff,
} from 'lucide-react';
import { SERVICE_STATUS, getStatusTheme } from '../utils/formatters';

function getStatusIcon(status) {
  switch (status) {
    case SERVICE_STATUS.CONNECTED:
      return CheckCircle2;
    case SERVICE_STATUS.NOT_CONFIGURED:
      return AlertTriangle;
    case SERVICE_STATUS.CHECKING:
      return Loader2;
    case SERVICE_STATUS.DISCONNECTED:
      return WifiOff;
    case SERVICE_STATUS.ERROR:
    default:
      return AlertCircle;
  }
}

export default function StatusBadge({ status, size = 'md' }) {
  const theme = getStatusTheme(status);
  const Icon = getStatusIcon(status);
  const isChecking = status === SERVICE_STATUS.CHECKING;
  const padding = size === 'sm' ? 'px-2 py-0.5 text-[11px]' : 'px-2.5 py-1 text-xs';

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-medium ${padding} ${theme.badge}`}
    >
      <Icon
        className={`h-3.5 w-3.5 shrink-0 ${isChecking ? 'animate-spin' : ''}`}
        aria-hidden="true"
      />
      <span>{status}</span>
    </span>
  );
}
