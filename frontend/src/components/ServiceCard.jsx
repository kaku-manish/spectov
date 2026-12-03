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
      className={`flex flex-col justify-between rounded-xl border border-slate-800/80 bg-[#0b1120]/95 p-5 transition-all hover:border-slate-700/80 ${theme.glow}`}
    >
      <div>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-slate-800 bg-slate-900/90 text-cyan-400">
              {Icon && <Icon className="h-5 w-5" aria-hidden="true" />}
            </div>
            <div>
              <h2 className="text-base font-semibold text-white">
                {service.display_name}
              </h2>
              <p className="text-xs text-slate-400">{service.subtitle}</p>
            </div>
          </div>

          <StatusBadge status={isChecking ? SERVICE_STATUS.CHECKING : service.status} />
        </div>

        <p className="mt-4 text-sm text-slate-300">{service.message}</p>

        {service.error && (
          <div className="mt-3 rounded-lg border border-red-500/20 bg-red-500/5 px-3 py-2 text-xs text-red-200/90">
            {service.error}
          </div>
        )}

        {detailEntries.length > 0 && (
          <dl className="mt-4 grid grid-cols-1 gap-2 rounded-lg border border-slate-800/70 bg-slate-950/60 p-3 sm:grid-cols-2">
            {detailEntries.map(([key, val]) => (
              <div key={key} className="min-w-0">
                <dt className="text-[11px] uppercase tracking-wider text-slate-500">
                  {key.replaceAll('_', ' ')}
                </dt>
                <dd className="truncate font-mono text-xs text-slate-200" title={String(val)}>
                  {String(val)}
                </dd>
              </div>
            ))}
          </dl>
        )}
      </div>

      <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-800/80 pt-3.5 text-xs text-slate-400">
        <div className="flex flex-wrap items-center gap-4">
          <span className="inline-flex items-center gap-1.5 font-mono">
            <Gauge className="h-3.5 w-3.5 text-cyan-400/80" aria-hidden="true" />
            {formatLatency(service.latency_ms)}
          </span>
          <span className="inline-flex items-center gap-1.5 font-mono">
            <Clock className="h-3.5 w-3.5 text-purple-400/80" aria-hidden="true" />
            {formatTimestamp(service.checked_at)}
          </span>
        </div>

        {onRetest && (
          <button
            type="button"
            onClick={() => onRetest(service.service)}
            disabled={isChecking}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/80 bg-slate-900 px-2.5 py-1 text-xs font-medium text-slate-200 transition hover:border-cyan-500/40 hover:text-cyan-300 disabled:cursor-not-allowed disabled:opacity-50"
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
