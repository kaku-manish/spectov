import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  Database,
  Network,
  Scale,
  Search,
  ShieldAlert,
  SlidersHorizontal,
  Sparkles,
} from 'lucide-react';
import MemoryStatusBadge from '../components/MemoryStatusBadge';
import PageHeader from '../components/PageHeader';
import DataTable from '../components/common/DataTable';
import SourceBadge from '../components/common/SourceBadge';
import ExplorerConflictsTab from '../components/explorer/ExplorerConflictsTab';
import ExplorerDecisionsTab from '../components/explorer/ExplorerDecisionsTab';
import ExplorerGraphView from '../components/explorer/ExplorerGraphView';
import MemoryDetailDrawer from '../components/explorer/MemoryDetailDrawer';
import {
  archiveMemory,
  fetchDependencies,
  fetchMemories,
  fetchMemoryById,
  fetchMemoryEvents,
  fetchMemoryHistory,
  fetchSources,
  findRelatedMemories,
  semanticSearch,
  supersedeMemory,
  updateMemoryMetadata,
} from '../services/memoryService';
import { fetchMemoryEvidence } from '../services/queryService';
import {
  formatContextSummary,
  formatPropertyLabel,
  sanitizeClientError,
} from '../utils/formatters';

const STATUS_PILLS = [
  { label: 'All', value: '' },
  { label: 'Current', value: 'current' },
  { label: 'Historical', value: 'historical' },
  { label: 'Disputed', value: 'disputed' },
  { label: 'Pending Review', value: 'pending_review' },
  { label: 'Archived', value: 'archived' },
];

export default function MemoryExplorerPage({ systemState, defaultTab = 'memories' }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialTab = searchParams.get('tab') || defaultTab;
  const [activeTab, setActiveTab] = useState(initialTab);

  const [searchMode, setSearchMode] = useState('keyword');
  const [showMoreFilters, setShowMoreFilters] = useState(false);
  const [sortKey, setSortKey] = useState('recorded_at');
  const [sortDir, setSortDir] = useState('desc');

  const [memories, setMemories] = useState([]);
  const [total, setTotal] = useState(0);
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [semanticQuery, setSemanticQuery] = useState('');
  const [semanticHits, setSemanticHits] = useState([]);
  const [semanticLoading, setSemanticLoading] = useState(false);

  const [filters, setFilters] = useState({
    search: '',
    status: '',
    context: '',
    source_id: '',
    date_from: '',
    date_to: '',
  });
  const [page, setPage] = useState(1);
  const pageSize = 12;

  // Detail Drawer state
  const [selected, setSelected] = useState(null);
  const [evidence, setEvidence] = useState(null);
  const [relatedMemories, setRelatedMemories] = useState([]);
  const [dependencies, setDependencies] = useState(null);
  const [history, setHistory] = useState(null);
  const [events, setEvents] = useState([]);
  const [detailLoading, setDetailLoading] = useState(false);
  const [actionBusy, setActionBusy] = useState(false);
  const [actionError, setActionError] = useState(null);

  const counts = systemState?.dashboard?.counts || {};
  const dbUnavailable = Boolean(
    systemState?.dashboard && systemState.dashboard.database_available === false
  );
  const openConflicts = counts.open_conflicts ?? 0;

  useEffect(() => {
    const paramTab = searchParams.get('tab');
    if (paramTab && ['memories', 'conflicts', 'decisions', 'graph'].includes(paramTab)) {
      setActiveTab(paramTab);
    }
  }, [searchParams]);

  const switchTab = (nextTab, extraParams = {}) => {
    setActiveTab(nextTab);
    const next = new URLSearchParams(searchParams);
    if (nextTab === 'memories') next.delete('tab');
    else next.set('tab', nextTab);
    Object.entries(extraParams).forEach(([k, v]) => {
      if (v) next.set(k, v);
      else next.delete(k);
    });
    setSearchParams(next, { replace: true });
  };

  const loadMemories = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchMemories({
        ...filters,
        limit: pageSize,
        offset: (page - 1) * pageSize,
      });
      setMemories(data.items || []);
      setTotal(data.total || 0);
    } catch (err) {
      setMemories([]);
      setTotal(0);
      setError(
        sanitizeClientError(
          err,
          'Unable to load memories from the database. Check connectivity and try again.'
        )
      );
    } finally {
      setLoading(false);
    }
  }, [filters, page]);

  useEffect(() => {
    fetchSources()
      .then((res) => setSources(res.items || []))
      .catch(() => setSources([]));
  }, []);

  useEffect(() => {
    if (activeTab === 'memories' && searchMode === 'keyword') {
      loadMemories();
    }
  }, [activeTab, searchMode, loadMemories]);

  const inspectMemory = useCallback(async (mem) => {
    setSelected(mem);
    setActionError(null);
    setDetailLoading(true);
    setEvidence(null);
    setRelatedMemories([]);
    setDependencies(null);
    setHistory(null);
    setEvents([]);

    try {
      const [evRes, histRes, evList, depRes, relRes] = await Promise.all([
        fetchMemoryEvidence(mem.memory_id).catch(() => null),
        fetchMemoryHistory(mem.memory_id).catch(() => null),
        fetchMemoryEvents(mem.memory_id).catch(() => []),
        mem.entity_id
          ? fetchDependencies(mem.entity_id).catch(() => null)
          : Promise.resolve(null),
        findRelatedMemories({
          entity: mem.entity,
          entity_id: mem.entity_id,
          property: mem.property,
          value: mem.value,
          context: mem.context || {},
          raw_text: mem.raw_text || '',
        }).catch(() => null),
      ]);
      setEvidence(evRes);
      setHistory(histRes);
      setEvents(evList || []);
      setDependencies(depRes);
      setRelatedMemories(relRes?.candidates || []);
    } finally {
      setDetailLoading(false);
    }
  }, []);

  const openMemoryById = useCallback(
    async (memoryId) => {
      if (!memoryId) return;
      try {
        const mem = await fetchMemoryById(memoryId);
        if (mem) {
          switchTab('memories');
          inspectMemory(mem);
        }
      } catch {
        // Ignore missing memory
      }
    },
    [inspectMemory]
  );

  useEffect(() => {
    const requestedMemoryId = searchParams.get('memory_id');
    if (!requestedMemoryId) return;
    fetchMemoryById(requestedMemoryId)
      .then((mem) => {
        if (mem) inspectMemory(mem);
      })
      .catch(() => {});
  }, [searchParams, inspectMemory]);

  async function handleSemanticSearch(e) {
    e?.preventDefault?.();
    if (!semanticQuery.trim()) return;
    setSemanticLoading(true);
    setError(null);
    try {
      const res = await semanticSearch({
        query: semanticQuery.trim(),
        top_k: 10,
      });
      setSemanticHits(res.results || []);
    } catch (err) {
      setSemanticHits([]);
      setError(
        sanitizeClientError(
          err,
          'Semantic search failed. Check database and embedding connectivity.'
        )
      );
    } finally {
      setSemanticLoading(false);
    }
  }

  async function handleSaveMetadata(mem, editTags, editReason) {
    setActionBusy(true);
    setActionError(null);
    try {
      const tags = editTags
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean);
      const updated = await updateMemoryMetadata(mem.memory_id, {
        tags,
        reason: editReason.trim() || 'Metadata updated from Explorer',
      });
      await Promise.all([
        inspectMemory(updated),
        loadMemories(),
        systemState?.refreshDashboard?.(),
      ]);
    } catch (err) {
      setActionError(sanitizeClientError(err, 'Failed to update tags.'));
    } finally {
      setActionBusy(false);
    }
  }

  async function handleSupersede(mem, supersedeForm) {
    setActionBusy(true);
    setActionError(null);
    try {
      const result = await supersedeMemory(mem.memory_id, {
        value: supersedeForm.value.trim(),
        raw_text: supersedeForm.raw_text.trim(),
        source_id: supersedeForm.source_id || mem.source_id,
        valid_from: supersedeForm.valid_from,
        reason: supersedeForm.reason.trim() || 'Updated via Memory Explorer',
      });
      await Promise.all([
        inspectMemory(result.new_memory),
        loadMemories(),
        systemState?.refreshDashboard?.(),
      ]);
    } catch (err) {
      setActionError(sanitizeClientError(err, 'Failed to update version.'));
    } finally {
      setActionBusy(false);
    }
  }

  async function handleArchive(mem) {
    setActionBusy(true);
    setActionError(null);
    try {
      const archived = await archiveMemory(
        mem.memory_id,
        'Archived from Memory Explorer'
      );
      await Promise.all([
        inspectMemory(archived),
        loadMemories(),
        systemState?.refreshDashboard?.(),
      ]);
    } catch (err) {
      setActionError(sanitizeClientError(err, 'Failed to archive memory.'));
    } finally {
      setActionBusy(false);
    }
  }

  const columns = [
    {
      key: 'entity',
      label: 'Entity',
      sortable: true,
      render: (m) => (
        <span className="font-heading font-semibold text-[#1C201C]">{m.entity}</span>
      ),
    },
    {
      key: 'property',
      label: 'Property',
      sortable: true,
      render: (m) => (
        <span className="text-[#4B524B]">{formatPropertyLabel(m.property)}</span>
      ),
    },
    {
      key: 'value',
      label: 'Value',
      render: (m) => (
        <span className="inline-block max-w-[180px] truncate font-semibold text-[#1C201C]">
          {m.value}
        </span>
      ),
    },
    {
      key: 'context',
      label: 'Context',
      render: (m) => (
        <span className="rounded-md bg-[#F2F2ED] px-2 py-0.5 text-[11px] font-medium text-[#4338CA]">
          {formatContextSummary(m.context)}
        </span>
      ),
    },
    {
      key: 'status',
      label: 'Status',
      sortable: true,
      render: (m) => <MemoryStatusBadge status={m.status} size="sm" />,
    },
    {
      key: 'source_name',
      label: 'Source',
      render: (m) => (
        <SourceBadge
          sourceName={m.source_name || m.source_id}
          sourceType={m.source_type}
          verified={Boolean(m.source_verified)}
          reliability={m.source_reliability}
        />
      ),
    },
    {
      key: 'actions',
      label: 'Actions',
      render: (m) => (
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              inspectMemory(m);
            }}
            className="mm-btn-secondary rounded-lg px-2.5 py-1 text-[11px] font-medium"
          >
            Inspect
          </button>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              switchTab('graph', { entity_id: m.entity_id || '' });
            }}
            className="mm-btn-secondary rounded-lg px-2.5 py-1 text-[11px] font-medium text-[#625BF6]"
          >
            Graph
          </button>
        </div>
      ),
    },
  ];

  const sortedMemories = [...memories].sort((a, b) => {
    const av = String(a[sortKey] ?? '');
    const bv = String(b[sortKey] ?? '');
    return sortDir === 'asc' ? av.localeCompare(bv) : bv.localeCompare(av);
  });

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <PageHeader
        title="Memory Explorer"
        subtitle="Browse stored memories, resolve conflicts, inspect decision history, and explore the knowledge graph."
        actions={
          <button
            type="button"
            onClick={() =>
              switchTab(activeTab === 'graph' ? 'memories' : 'graph')
            }
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold transition ${
              activeTab === 'graph'
                ? 'mm-btn-primary'
                : 'mm-btn-secondary text-[#625BF6]'
            }`}
          >
            <Network className="h-4 w-4" aria-hidden="true" />
            {activeTab === 'graph' ? 'Back to Memories' : 'View Knowledge Graph'}
          </button>
        }
      />

      {/* Compact Overview + Integrated Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          role="tablist"
          aria-label="Explorer views"
          className="inline-flex flex-wrap rounded-xl border border-[#1C201C]/12 bg-white p-1 text-xs font-medium"
        >
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'memories'}
            onClick={() => switchTab('memories')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 transition ${
              activeTab === 'memories'
                ? 'bg-[#625BF6] font-semibold text-white'
                : 'text-[#4B524B] hover:text-[#1C201C]'
            }`}
          >
            <Database className="h-3.5 w-3.5" aria-hidden="true" />
            Memories
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'conflicts'}
            onClick={() => switchTab('conflicts')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 transition ${
              activeTab === 'conflicts'
                ? 'bg-[#625BF6] font-semibold text-white'
                : 'text-[#4B524B] hover:text-[#1C201C]'
            }`}
          >
            <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
            Conflicts
            {openConflicts > 0 && (
              <span
                className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold ${
                  activeTab === 'conflicts'
                    ? 'bg-white text-[#625BF6]'
                    : 'bg-[#E76F51] text-white'
                }`}
              >
                {openConflicts}
              </span>
            )}
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'decisions'}
            onClick={() => switchTab('decisions')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 transition ${
              activeTab === 'decisions'
                ? 'bg-[#625BF6] font-semibold text-white'
                : 'text-[#4B524B] hover:text-[#1C201C]'
            }`}
          >
            <Scale className="h-3.5 w-3.5" aria-hidden="true" />
            Decision History
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'graph'}
            onClick={() => switchTab('graph')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 transition ${
              activeTab === 'graph'
                ? 'bg-[#625BF6] font-semibold text-white'
                : 'text-[#4B524B] hover:text-[#1C201C]'
            }`}
          >
            <Network className="h-3.5 w-3.5" aria-hidden="true" />
            Knowledge Graph
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs text-[#4B524B]">
          {dbUnavailable ? (
            <span className="text-[#9F361C]">Primary graph storage unavailable</span>
          ) : (
            <>
              <span>
                Total: <strong className="text-[#1C201C]">{counts.total_memories ?? total}</strong>
              </span>
              <span>·</span>
              <span>
                Current: <strong className="text-emerald-700">{counts.current_memories ?? 0}</strong>
              </span>
              <span>·</span>
              <span>
                Historical: <strong className="text-slate-700">{counts.historical_memories ?? 0}</strong>
              </span>
              <span>·</span>
              <span>
                Open Conflicts:{' '}
                <strong className={openConflicts > 0 ? 'text-[#C84A2A]' : 'text-[#1C201C]'}>
                  {openConflicts}
                </strong>
              </span>
            </>
          )}
        </div>
      </div>

      {/* Tab Contents */}
      {activeTab === 'conflicts' ? (
        <ExplorerConflictsTab
          highlightedConflictId={searchParams.get('conflict_id') || ''}
          systemState={systemState}
        />
      ) : activeTab === 'decisions' ? (
        <ExplorerDecisionsTab onOpenMemory={openMemoryById} />
      ) : activeTab === 'graph' ? (
        <ExplorerGraphView
          initialEntityId={searchParams.get('entity_id') || ''}
          systemState={systemState}
        />
      ) : (
        <div className="space-y-4">
          {/* Search & Status Filters */}
          <div className="mm-card space-y-3 p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              {/* Status filter pills */}
              <div className="flex flex-wrap items-center gap-1.5">
                {STATUS_PILLS.map((pill) => {
                  const active = filters.status === pill.value && searchMode === 'keyword';
                  return (
                    <button
                      key={pill.label}
                      type="button"
                      onClick={() => {
                        setSearchMode('keyword');
                        setPage(1);
                        setFilters((p) => ({ ...p, status: pill.value }));
                      }}
                      className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                        active
                          ? 'bg-[#625BF6] font-semibold text-white'
                          : 'bg-[#F8F8F5] text-[#4B524B] hover:bg-[#F2F2ED] hover:text-[#1C201C]'
                      }`}
                    >
                      {pill.label}
                    </button>
                  );
                })}
              </div>

              {/* Search Mode Switch */}
              <div className="inline-flex rounded-lg border border-[#1C201C]/12 bg-[#F8F8F5] p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => setSearchMode('keyword')}
                  className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 font-medium ${
                    searchMode === 'keyword'
                      ? 'bg-white text-[#1C201C] shadow-xs'
                      : 'text-[#6B726B]'
                  }`}
                >
                  <Search className="h-3 w-3" />
                  Keyword
                </button>
                <button
                  type="button"
                  onClick={() => setSearchMode('semantic')}
                  className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 font-medium ${
                    searchMode === 'semantic'
                      ? 'bg-[#625BF6] text-white shadow-xs'
                      : 'text-[#6B726B]'
                  }`}
                >
                  <Sparkles className="h-3 w-3" />
                  Semantic
                </button>
              </div>
            </div>

            {searchMode === 'keyword' ? (
              <div className="space-y-3">
                <div className="flex flex-wrap items-center gap-2.5">
                  <div className="relative min-w-[220px] flex-1">
                    <Search
                      className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#6B726B]"
                      aria-hidden="true"
                    />
                    <input
                      value={filters.search}
                      onChange={(e) => {
                        setPage(1);
                        setFilters((p) => ({ ...p, search: e.target.value }));
                      }}
                      placeholder="Search entity, property, or value..."
                      className="w-full rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] py-2 pr-3 pl-9 text-xs text-[#1C201C] placeholder:text-[#6B726B] focus:border-[#625BF6] focus:bg-white focus:outline-none"
                    />
                  </div>
                  <button
                    type="button"
                    onClick={() => setShowMoreFilters((v) => !v)}
                    className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-medium"
                  >
                    <SlidersHorizontal className="h-3.5 w-3.5 text-[#625BF6]" />
                    More Filters
                  </button>
                </div>

                {showMoreFilters && (
                  <div className="grid grid-cols-1 gap-3 border-t border-[#1C201C]/10 pt-3 sm:grid-cols-4">
                    <input
                      value={filters.context}
                      onChange={(e) => {
                        setPage(1);
                        setFilters((p) => ({ ...p, context: e.target.value }));
                      }}
                      placeholder="Context (e.g., production)"
                      className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-xs"
                    />
                    <select
                      value={filters.source_id}
                      onChange={(e) => {
                        setPage(1);
                        setFilters((p) => ({ ...p, source_id: e.target.value }));
                      }}
                      className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-xs"
                    >
                      <option value="">All Sources</option>
                      {sources.map((src) => (
                        <option key={src.source_id} value={src.source_id}>
                          {src.source_name}
                        </option>
                      ))}
                    </select>
                    <input
                      type="date"
                      title="Valid From >="
                      value={filters.date_from}
                      onChange={(e) => {
                        setPage(1);
                        setFilters((p) => ({ ...p, date_from: e.target.value }));
                      }}
                      className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-xs"
                    />
                    <input
                      type="date"
                      title="Valid From <="
                      value={filters.date_to}
                      onChange={(e) => {
                        setPage(1);
                        setFilters((p) => ({ ...p, date_to: e.target.value }));
                      }}
                      className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-xs"
                    />
                  </div>
                )}
              </div>
            ) : (
              <form onSubmit={handleSemanticSearch} className="flex flex-wrap gap-2.5">
                <div className="relative min-w-[220px] flex-1">
                  <Sparkles
                    className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#625BF6]"
                    aria-hidden="true"
                  />
                  <input
                    value={semanticQuery}
                    onChange={(e) => setSemanticQuery(e.target.value)}
                    placeholder="Search memories by meaning, e.g., What Python runtime is Server A using?"
                    className="w-full rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] py-2 pr-3 pl-9 text-xs text-[#1C201C] placeholder:text-[#6B726B] focus:border-[#625BF6] focus:bg-white focus:outline-none"
                  />
                </div>
                <button
                  type="submit"
                  disabled={semanticLoading || !semanticQuery.trim()}
                  className="mm-btn-primary rounded-xl px-4 py-2 text-xs font-semibold disabled:opacity-50"
                >
                  {semanticLoading ? 'Searching...' : 'Search'}
                </button>
              </form>
            )}
          </div>

          {error && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E76F51]/40 bg-orange-50 p-4 text-xs text-[#9F361C]">
              <div className="flex items-center gap-2">
                <AlertCircle className="h-4 w-4 shrink-0 text-[#E76F51]" />
                <span>{error}</span>
              </div>
              <button
                type="button"
                onClick={searchMode === 'keyword' ? loadMemories : handleSemanticSearch}
                className="mm-btn-secondary rounded-lg px-3 py-1.5 font-semibold"
              >
                Retry
              </button>
            </div>
          )}

          {searchMode === 'keyword' ? (
            <DataTable
              loading={loading}
              columns={columns}
              rows={sortedMemories}
              rowKey="memory_id"
              selectedRowId={selected?.memory_id}
              onRowClick={(mem) => inspectMemory(mem)}
              sortKey={sortKey}
              sortDir={sortDir}
              onSort={(key) => {
                if (sortKey === key) {
                  setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
                } else {
                  setSortKey(key);
                  setSortDir('asc');
                }
              }}
              page={page}
              pageSize={pageSize}
              total={total}
              onPageChange={setPage}
              emptyTitle="No memories found"
              emptyDescription="Try clearing filters, or add a new memory using Add Memory."
            />
          ) : semanticLoading ? (
            <div className="mm-card p-8 text-center text-sm text-[#6B726B]">
              Searching memories semantically...
            </div>
          ) : semanticHits.length === 0 ? (
            <div className="mm-card border-dashed p-10 text-center text-xs text-[#6B726B]">
              Enter a semantic search query above to match stored memories by meaning.
            </div>
          ) : (
            <div className="space-y-2.5">
              {semanticHits.map((hit) => {
                const mem = hit.memory;
                return (
                  <div
                    key={mem.memory_id}
                    onClick={() => inspectMemory(mem)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') inspectMemory(mem);
                    }}
                    className="mm-card flex flex-wrap items-center justify-between gap-3 p-4 transition hover:border-[#625BF6]/40"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-heading text-sm font-bold text-[#1C201C]">
                          {mem.entity} · {formatPropertyLabel(mem.property)}: {mem.value}
                        </span>
                        <MemoryStatusBadge status={mem.status} size="sm" />
                        <span className="rounded-md bg-[#F2F2ED] px-2 py-0.5 text-[11px] text-[#4338CA]">
                          {formatContextSummary(mem.context)}
                        </span>
                      </div>
                      <p className="text-xs text-[#4B524B]">{mem.raw_text}</p>
                    </div>
                    <span className="rounded-full bg-[#625BF6]/10 px-2.5 py-1 font-mono text-[11px] font-semibold text-[#625BF6]">
                      {Math.round(Number(hit.semantic_similarity) * 100)}% match
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Memory Detail Drawer */}
      <MemoryDetailDrawer
        memory={selected}
        evidence={evidence}
        relatedMemories={relatedMemories}
        dependencies={dependencies}
        history={history}
        events={events}
        sources={sources}
        detailLoading={detailLoading}
        actionBusy={actionBusy}
        actionError={actionError}
        onClose={() => setSelected(null)}
        onSaveMetadata={handleSaveMetadata}
        onSupersede={handleSupersede}
        onArchive={handleArchive}
        onOpenConflict={(conflictId) => {
          setSelected(null);
          switchTab('conflicts', { conflict_id: conflictId });
        }}
        onOpenGraph={(entityId) => {
          setSelected(null);
          switchTab('graph', { entity_id: entityId || '' });
        }}
      />
    </div>
  );
}
