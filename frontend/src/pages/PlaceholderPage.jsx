import { Link } from 'react-router-dom';
import { Activity, CheckCircle2, Clock, Info } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import { FUTURE_PAGE_SPECS } from '../utils/navigation';

export default function PlaceholderPage({ pageKey }) {
  const spec = FUTURE_PAGE_SPECS[pageKey];
  if (!spec) {
    return null;
  }

  const Icon = spec.icon;

  return (
    <div className="space-y-6">
      <PageHeader
        title={spec.title}
        subtitle={spec.subtitle}
        badge={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-purple-500/30 bg-purple-500/10 px-3 py-0.5 text-xs font-medium text-purple-300">
            <Clock className="h-3.5 w-3.5" aria-hidden="true" />
            Coming in Future Phase
          </span>
        }
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <section className="rounded-2xl border border-slate-800/80 bg-[#0b1120]/95 p-6 lg:col-span-2">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl border border-cyan-500/25 bg-cyan-500/10 text-cyan-400">
              <Icon className="h-6 w-6" aria-hidden="true" />
            </div>
            <div className="space-y-2">
              <span className="inline-block rounded bg-slate-800 px-2 py-0.5 font-mono text-[11px] text-cyan-300">
                Target Milestone: {spec.targetPhase}
              </span>
              <h2 className="text-lg font-semibold text-white">Planned Purpose</h2>
              <p className="text-sm leading-relaxed text-slate-300">
                {spec.plannedPurpose}
              </p>
            </div>
          </div>

          <div className="mt-6 border-t border-slate-800/80 pt-5">
            <h3 className="text-sm font-semibold text-white">
              Planned Architectural Capabilities
            </h3>
            <ul className="mt-3 space-y-2.5">
              {spec.plannedCapabilities.map((item) => (
                <li
                  key={item}
                  className="flex items-start gap-2.5 text-sm text-slate-300"
                >
                  <CheckCircle2
                    className="mt-0.5 h-4 w-4 shrink-0 text-blue-400"
                    aria-hidden="true"
                  />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <aside className="flex flex-col justify-between rounded-2xl border border-slate-800/80 bg-[#0b1120]/95 p-6">
          <div className="space-y-4">
            <div className="flex items-center gap-2 text-amber-300">
              <Info className="h-4 w-4 shrink-0" aria-hidden="true" />
              <h2 className="text-sm font-semibold">Phase 3.1 Scope Notice</h2>
            </div>
            <p className="text-xs leading-relaxed text-slate-400">
              Phase 3.1 stabilizes natural-language extraction, entity resolution,
              canonical normalization, Neo4j persistence, and ChromaDB semantic search.
              Automatic contradiction adjudication belongs to Phase 4, and Ask
              MemoryMesh conversational Q&A belongs to Phase 5.
            </p>
          </div>

          <div className="mt-6 space-y-2.5 border-t border-slate-800/80 pt-4">
            <Link
              to="/status"
              className="flex w-full items-center justify-center gap-2 rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-2.5 text-sm font-medium text-cyan-300 transition hover:bg-cyan-500/20"
            >
              <Activity className="h-4 w-4" aria-hidden="true" />
              Check Service Connections
            </Link>
            <Link
              to="/"
              className="flex w-full items-center justify-center rounded-xl border border-slate-800 bg-slate-900/80 px-4 py-2 text-xs font-medium text-slate-300 transition hover:border-slate-700 hover:text-white"
            >
              Return to Dashboard
            </Link>
          </div>
        </aside>
      </div>
    </div>
  );
}
