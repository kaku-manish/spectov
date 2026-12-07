import { Link } from 'react-router-dom';
import { ArrowRight, Database, PlayCircle } from 'lucide-react';

const WORKFLOW_STEPS = [
  'Natural Language Input',
  'Extract Facts',
  'Compare Existing Knowledge',
  'Reason and Decide',
  'Store and Retrieve',
];

const CORE_TECHNOLOGIES = [
  'Gemini AI',
  'Neo4j',
  'ChromaDB',
  'SentenceTransformer',
  'FastAPI',
];

export default function DashboardPage({ systemState }) {
  const { dashboard, isLoadingDashboard } = systemState || {};
  const counts = dashboard?.counts || {};
  const dbUnavailable = Boolean(dashboard && dashboard.database_available === false && !isLoadingDashboard);

  const formatStatValue = (val) => {
    if (dbUnavailable || val === null || val === undefined) {
      return 'Unavailable';
    }
    return val;
  };

  const stats = [
    {
      label: 'Total Memories',
      value: formatStatValue(counts.total_memories),
      unavailable: dbUnavailable || counts.total_memories == null,
      tone: 'text-[#1C201C]',
      accent: 'border-t-2 border-t-[#625BF6]',
    },
    {
      label: 'Current Memories',
      value: formatStatValue(counts.current_memories),
      unavailable: dbUnavailable || counts.current_memories == null,
      tone: 'text-emerald-700',
      accent: 'border-t-2 border-t-emerald-500',
    },
    {
      label: 'Historical Memories',
      value: formatStatValue(counts.historical_memories),
      unavailable: dbUnavailable || counts.historical_memories == null,
      tone: 'text-slate-700',
      accent: 'border-t-2 border-t-slate-400',
    },
    {
      label: 'Open Conflicts',
      value: formatStatValue(counts.open_conflicts),
      unavailable: dbUnavailable || counts.open_conflicts == null,
      tone: !dbUnavailable && (counts.open_conflicts ?? 0) > 0 ? 'text-[#C84A2A]' : 'text-[#1C201C]',
      accent:
        !dbUnavailable && (counts.open_conflicts ?? 0) > 0
          ? 'border-t-2 border-t-[#E76F51]'
          : 'border-t-2 border-t-slate-300',
    },
  ];

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6 py-2 sm:py-4">
      {/* Hero Section */}
      <section className="mm-card-elevated px-6 py-8 sm:px-10 sm:py-10">
        <div className="max-w-3xl space-y-4">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#1C201C]/12 bg-[#D5F24B]/35 px-3 py-1 text-xs font-medium text-[#1C201C]">
            <span className="h-1.5 w-1.5 rounded-full bg-[#625BF6]" aria-hidden="true" />
            Conflict-Aware Long-Term AI Memory
          </div>

          <h1 className="font-heading text-3xl font-bold tracking-tight text-[#1C201C] sm:text-4xl">
            Memory<span className="text-[#625BF6]">Mesh</span>
          </h1>

          <p className="text-base leading-relaxed text-[#4B524B]">
            MemoryMesh intelligently manages evolving information by detecting duplicates,
            identifying contradictions, preserving historical knowledge and retrieving reliable
            answers.
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-2">
            <Link
              to="/demo"
              className="mm-btn-primary inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold"
            >
              <PlayCircle className="h-4 w-4" aria-hidden="true" />
              Start Live Demo
            </Link>

            <Link
              to="/explorer"
              className="mm-btn-secondary inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold"
            >
              <Database className="h-4 w-4 text-[#625BF6]" aria-hidden="true" />
              Explore Memories
            </Link>
          </div>
        </div>
      </section>

      {/* Four Essential Memory Statistics */}
      <section aria-label="Memory Overview" className="space-y-2.5">
        <div className="grid grid-cols-2 gap-3.5 lg:grid-cols-4">
          {stats.map((stat) => (
            <div key={stat.label} className={`mm-card px-5 py-4 ${stat.accent}`}>
              <p className="text-xs font-medium text-[#6B726B]">{stat.label}</p>
              {isLoadingDashboard ? (
                <div className="mt-2 h-8 w-16 animate-pulse rounded-md bg-[#F2F2ED]" />
              ) : stat.unavailable ? (
                <p className="mt-2.5 text-sm font-medium text-[#6B726B]">
                  {stat.value}
                </p>
              ) : (
                <p className={`mt-1.5 font-heading text-3xl font-bold tracking-tight ${stat.tone}`}>
                  {stat.value}
                </p>
              )}
            </div>
          ))}
        </div>

        {dbUnavailable && (
          <p className="px-1 text-xs text-[#6B726B]">
            Primary graph storage is currently unavailable. Use{' '}
            <Link to="/demo" className="font-medium text-[#625BF6] hover:underline">
              Live Demo
            </Link>{' '}
            to run the full MemoryMesh pipeline in an isolated sandbox.
          </p>
        )}
      </section>

      {/* Compact Visual Workflow */}
      <section className="mm-card px-6 py-5">
        <h2 className="mb-3.5 text-xs font-semibold uppercase tracking-wider text-[#6B726B]">
          How Information Flows
        </h2>
        <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
          {WORKFLOW_STEPS.map((step, index) => (
            <div key={step} className="flex items-center gap-2 md:flex-1">
              <div className="flex w-full items-center gap-2.5 rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] px-3 py-2.5">
                <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[#625BF6]/12 text-[11px] font-bold text-[#625BF6]">
                  {index + 1}
                </span>
                <span className="text-xs font-medium text-[#1C201C]">{step}</span>
              </div>
              {index < WORKFLOW_STEPS.length - 1 && (
                <ArrowRight
                  className="hidden h-4 w-4 shrink-0 text-[#6B726B] md:block"
                  aria-hidden="true"
                />
              )}
            </div>
          ))}
        </div>
      </section>

      {/* Core Technologies */}
      <section className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#1C201C]/10 bg-white px-6 py-3.5">
        <span className="text-xs font-semibold uppercase tracking-wider text-[#6B726B]">
          Core Technologies
        </span>
        <div className="flex flex-wrap items-center gap-2 text-xs font-medium text-[#1C201C]">
          {CORE_TECHNOLOGIES.map((tech, idx) => (
            <span key={tech} className="inline-flex items-center gap-2">
              <span className="rounded-md bg-[#F8F8F5] px-2.5 py-1 ring-1 ring-[#1C201C]/10">
                {tech}
              </span>
              {idx < CORE_TECHNOLOGIES.length - 1 && (
                <span className="text-[#6B726B]/50" aria-hidden="true">
                  ·
                </span>
              )}
            </span>
          ))}
        </div>
      </section>
    </div>
  );
}
