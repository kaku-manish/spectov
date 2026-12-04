import { Clock, Gauge, RefreshCw } from 'lucide-react';
import StatusBadge from './StatusBadge';
import {
  SERVICE_STATUS,
  formatLatency,
  formatTimestamp,
  getStatusTheme,
} from '../utils/formatters';

export default function ServiceCard({
  service,
  icon: Icon,
  onRetest,
  isRetesting = false,
}) {
  const theme = getStatusTheme(service.status);
  const isChecking = isRetesting || service.status === SERVICE_STATUS.CHECKING;

  const detailEntries = Object.entries(service.details || {}).filter(
    ([, val]) => val !== null && val !== undefined && val !== ''
  );

  return (
    <article
      className={`atlas-card flex flex-col justify-between p-5 transition-all hover:border-[#202420]/35 ${theme.glow}`}
    >
      <div>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-[#202420]/20 bg-[#EFEFE8] text-[#625BF6]">
              {Icon && <Icon className="h-5 w-5" aria-hidden="true" />}
            </div>
            <div>
              <h2 className="font-heading text-base font-bold text-[#202420]">
                {service.display_name}
              </h2>
              <p className="text-xs text-[#5C635C]">{service.subtitle}</p>
            </div>
          </div>

          <StatusBadge status={isChecking ? SERVICE_STATUS.CHECKING : service.status} />
        </div>

        <p className="mt-4 text-sm text-[#3A3F3A]">{service.message}</p>

        {service.error && (
          <div className="mt-3 rounded-xl border border-[#E76F51]/45 bg-[#E76F51]/10 px-3 py-2 text-xs text-[#8C2D15]">
            {service.error}
          </div>
        )}

        {detailEntries.length > 0 && (
          <dl className="mt-4 grid grid-cols-1 gap-2 rounded-xl border border-[#202420]/10 bg-[#F7F7F2] p-3 sm:grid-cols-2">
            {detailEntries.map(([key, val]) => (
              <div key={key} className="min-w-0">
                <dt className="font-mono text-[10px] uppercase tracking-wider text-[#6C726B]">
                  {key.replaceAll('_', ' ')}
                </dt>
                <dd className="truncate font-mono text-xs font-medium text-[#202420]" title={String(val)}>
                  {String(val)}
                </dd>
              </div>
            ))}
          </dl>
        )}
      </div>

      <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-[#202420]/10 pt-3.5 text-xs text-[#5C635C]">
        <div className="flex flex-wrap items-center gap-4">
          <span className="inline-flex items-center gap-1.5 font-mono">
            <Gauge className="h-3.5 w-3.5 text-[#625BF6]" aria-hidden="true" />
            {formatLatency(service.latency_ms)}
          </span>
          <span className="inline-flex items-center gap-1.5 font-mono">
            <Clock className="h-3.5 w-3.5 text-[#5C635C]" aria-hidden="true" />
            {formatTimestamp(service.checked_at)}
          </span>
        </div>

        {onRetest && (
          <button
            type="button"
            onClick={() => onRetest(service.service)}
            disabled={isChecking}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#202420]/25 bg-white px-3 py-1.5 text-xs font-semibold text-[#202420] transition hover:border-[#202420] hover:bg-[#D5F24B] disabled:cursor-not-allowed disabled:opacity-50"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${isChecking ? 'animate-spin' : ''}`}
              aria-hidden="true"
            />
            Test
          </button>
        )}
      </div>
    </article>
  );
}
