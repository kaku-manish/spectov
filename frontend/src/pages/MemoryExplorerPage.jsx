import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  Archive,
  ChevronLeft,
  ChevronRight,
  Database,
  Edit3,
  GitCommitHorizontal,
  History,
  Info,
  Search,
  Share2,
  ShieldCheck,
  Sparkles,
  X,
} from 'lucide-react';
import MemoryStatusBadge from '../components/MemoryStatusBadge';
import PageHeader from '../components/PageHeader';
import ConfidenceIndicator from '../components/common/ConfidenceIndicator';
import DataTable from '../components/common/DataTable';
import SourceBadge from '../components/common/SourceBadge';
import {
  archiveMemory,
  fetchMemories,
  fetchMemoryById,
  fetchMemoryEvents,
  fetchMemoryHistory,
  fetchSources,
  semanticSearch,
  supersedeMemory,
  updateMemoryMetadata,
} from '../services/memoryService';
import {
  formatContextSummary,
  formatDateTime,
  sanitizeClientError,
} from '../utils/formatters';

const STATUS_OPTIONS = [
  '',
  'current',
  'historical',
  'disputed',
  'pending_review',
  'scheduled',
  'rejected',
  'archived',
];

export default function MemoryExplorerPage({ systemState }) {
  const [searchParams] = useSearchParams();
  const [searchMode, setSearchMode] = useState('keyword'); // 'keyword' | 'semantic'
  const [viewMode, setViewMode] = useState('table'); // 'table' | 'cards'
  const [sortKey, setSortKey] = useState('recorded_at');
  const [sortDir, setSortDir] = useState('desc');
  const [memories, setMemories] = useState([]);
  const [total, setTotal] = useState(0);
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Semantic search state
  const [semanticQuery, setSemanticQuery] = useState('');
  const [semanticHits, setSemanticHits] = useState([]);
  const [semanticMeta, setSemanticMeta] = useState(null);
  const [semanticLoading, setSemanticLoading] = useState(false);

  const [filters, setFilters] = useState({
    search: '',
    status: '',
    context: '',
    source_id: '',
    date_from: '',
    date_to: '',
  });
  const [page, setPage] = useState(0);
  const limit = 12;

  const [selected, setSelected] = useState(null);
  const [history, setHistory] = useState(null);
  const [events, setEvents] = useState([]);
  const [detailLoading, setDetailLoading] = useState(false);

  const [editingMeta, setEditingMeta] = useState(false);
  const [editTags, setEditTags] = useState('');
  const [editReason, setEditReason] = useState('Updated metadata tags');
  const [actionBusy, setActionBusy] = useState(false);
  const [actionError, setActionError] = useState(null);

  const [superseding, setSuperseding] = useState(false);
  const [supersedeForm, setSupersedeForm] = useState({
    value: '',
    raw_text: '',
    source_id: '',
    valid_from: '',
    reason: 'Manual superseding correction',
  });

  const loadMemories = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchMemories({
        ...filters,
        limit,
        offset: page * limit,
      });
      setMemories(data.items || []);
      setTotal(data.total || 0);
    } catch (err) {
      setMemories([]);
      setTotal(0);
      setError(
        sanitizeClientError(
          err,
          'Unable to load memories from Neo4j. Ensure database is configured.'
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
    if (searchMode === 'keyword') {
      loadMemories();
    }
  }, [loadMemories, searchMode]);

  useEffect(() => {
    const requestedMemoryId = searchParams.get('memory_id');
    if (!requestedMemoryId) return;
    let cancelled = false;
    fetchMemoryById(requestedMemoryId)
      .then((mem) => {
        if (!cancelled && mem) {
          inspectMemory(mem);
        }
      })
      .catch(() => {
        // Ignore unavailable deep-link ID cleanly
      });
    return () => {
      cancelled = true;
    };
  }, [searchParams]);

  async function handleSemanticSearch(e) {
    e?.preventDefault?.();
    if (!semanticQuery.trim()) return;
    setSemanticLoading(true);
    setError(null);
    try {
      const res = await semanticSearch({
        query: semanticQuery.trim(),
        top_k: 8,
      });
      setSemanticHits(res.results || []);
      setSemanticMeta({
        model_name: res.model_name,
        dimension: res.embedding_dimension,
        processing_time_ms: res.processing_time_ms,
      });
    } catch (err) {
      setSemanticHits([]);
      setError(
        sanitizeClientError(
          err,
          'Semantic search failed. Ensure embedding model, ChromaDB, and Neo4j are available.'
        )
      );
    } finally {
      setSemanticLoading(false);
    }
  }

  async function inspectMemory(mem) {
    setSelected(mem);
    setEditingMeta(false);
    setSuperseding(false);
    setActionError(null);
    setEditTags((mem.tags || []).join(', '));
    setSupersedeForm({
      value: mem.value,
      raw_text: '',
      source_id: mem.source_id,
      valid_from: '',
      reason: 'Manual superseding correction',
    });

    setDetailLoading(true);
    try {
      const [histRes, evRes] = await Promise.all([
        fetchMemoryHistory(mem.memory_id),
        fetchMemoryEvents(mem.memory_id),
      ]);
      setHistory(histRes);
      setEvents(evRes || []);
    } catch {
      setHistory(null);
      setEvents([]);
    } finally {
      setDetailLoading(false);
    }
  }

  async function handleSaveMetadata(e) {
    e.preventDefault();
    if (!selected) return;
    setActionBusy(true);
    setActionError(null);
    try {
      const tags = editTags
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean);
      const updated = await updateMemoryMetadata(selected.memory_id, {
        tags,
        reason: editReason.trim() || 'Metadata updated from Explorer',
      });
      setEditingMeta(false);
      await Promise.all([
        inspectMemory(updated),
        loadMemories(),
        systemState?.refreshDashboard?.(),
      ]);
    } catch (err) {
      setActionError(sanitizeClientError(err, 'Failed to update metadata.'));
    } finally {
      setActionBusy(false);
    }
  }

  async function handleSupersede(e) {
    e.preventDefault();
    if (!selected) return;
    setActionBusy(true);
    setActionError(null);
    try {
      const result = await supersedeMemory(selected.memory_id, {
        value: supersedeForm.value.trim(),
        raw_text: supersedeForm.raw_text.trim(),
        source_id: supersedeForm.source_id || selected.source_id,
        valid_from: supersedeForm.valid_from,
        reason: supersedeForm.reason.trim() || 'Superseded via Memory Explorer',
      });
      setSuperseding(false);
      await Promise.all([
        inspectMemory(result.new_memory),
        loadMemories(),
        systemState?.refreshDashboard?.(),
      ]);
    } catch (err) {
      setActionError(sanitizeClientError(err, 'Failed to supersede memory.'));
    } finally {
      setActionBusy(false);
    }
  }

  async function handleArchive() {
    if (!selected) return;
    setActionBusy(true);
    setActionError(null);
    try {
      const archived = await archiveMemory(
        selected.memory_id,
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

  const totalPages = Math.max(1, Math.ceil(total / limit));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Memory Explorer"
        subtitle="Query stored Neo4j memories by structured attributes or search semantically via SentenceTransformer + ChromaDB."
        badge={
          <span className="rounded-full border border-slate-700 bg-slate-900 px-2.5 py-0.5 font-mono text-xs text-cyan-300">
            {searchMode === 'keyword'
              ? `${total} total records`
              : `${semanticHits.length} semantic match(es)`}
          </span>
        }
        actions={
          <div className="inline-flex rounded-xl border border-slate-800 bg-slate-950 p-1">
            <button
              type="button"
              onClick={() => {
                setError(null);
                setSearchMode('keyword');
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                searchMode === 'keyword'
                  ? 'bg-slate-800 text-white'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              <Search className="h-3.5 w-3.5" aria-hidden="true" />
              Keyword Search
            </button>
            <button
              type="button"
              onClick={() => {
                setError(null);
                setSearchMode('semantic');
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                searchMode === 'semantic'
                  ? 'border border-cyan-500/30 bg-cyan-500/15 text-cyan-200'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              Semantic Search
            </button>
            {searchMode === 'keyword' && (
              <button
                type="button"
                onClick={() => setViewMode((v) => (v === 'table' ? 'cards' : 'table'))}
                className="ml-1 rounded-lg border border-[#253247] bg-[#111d30] px-2.5 py-1.5 text-xs font-medium text-slate-300 hover:border-cyan-500/40"
              >
                {viewMode === 'table' ? 'Cards View' : 'Table View'}
              </button>
            )}
          </div>
        }
      />

      {searchMode === 'keyword' ? (
        <section className="grid grid-cols-1 gap-3 rounded-2xl border border-slate-800/80 bg-[#0b1120]/95 p-4 md:grid-cols-3 xl:grid-cols-6">
          <div className="relative xl:col-span-2">
            <Search
              className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-500"
              aria-hidden="true"
            />
            <input
              value={filters.search}
              onChange={(e) => {
                setPage(0);
                setFilters((p) => ({ ...p, search: e.target.value }));
              }}
              placeholder="Search entity, property, or value..."
              className="w-full rounded-xl border border-slate-800 bg-slate-950 py-2 pr-3 pl-9 text-xs text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
            />
          </div>

          <select
            value={filters.status}
            onChange={(e) => {
              setPage(0);
              setFilters((p) => ({ ...p, status: e.target.value }));
            }}
            className="rounded-xl border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
          >
            <option value="">All Statuses</option>
            {STATUS_OPTIONS.filter(Boolean).map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </select>

          <input
            value={filters.context}
            onChange={(e) => {
              setPage(0);
              setFilters((p) => ({ ...p, context: e.target.value }));
            }}
            placeholder="Context (e.g., production)"
            className="rounded-xl border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
          />

          <select
            value={filters.source_id}
            onChange={(e) => {
              setPage(0);
              setFilters((p) => ({ ...p, source_id: e.target.value }));
            }}
            className="rounded-xl border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
          >
            <option value="">All Sources</option>
            {sources.map((src) => (
              <option key={src.source_id} value={src.source_id}>
                {src.source_name}
              </option>
            ))}
          </select>

          <div className="flex gap-2">
            <input
              type="date"
              title="Valid From >="
              value={filters.date_from}
              onChange={(e) => {
                setPage(0);
                setFilters((p) => ({ ...p, date_from: e.target.value }));
              }}
              className="w-1/2 rounded-xl border border-slate-800 bg-slate-950 px-2 py-2 text-[11px] text-white"
            />
            <input
              type="date"
              title="Valid From <="
              value={filters.date_to}
              onChange={(e) => {
                setPage(0);
                setFilters((p) => ({ ...p, date_to: e.target.value }));
              }}
              className="w-1/2 rounded-xl border border-slate-800 bg-slate-950 px-2 py-2 text-[11px] text-white"
            />
          </div>
        </section>
      ) : (
        <section className="space-y-3 rounded-2xl border border-cyan-500/25 bg-[#0b1120]/95 p-4">
          <form onSubmit={handleSemanticSearch} className="flex flex-wrap gap-3">
            <div className="relative min-w-[240px] flex-1">
              <Sparkles
                className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-cyan-400"
                aria-hidden="true"
              />
              <input
                value={semanticQuery}
                onChange={(e) => setSemanticQuery(e.target.value)}
                placeholder="Ask a semantic lookup query, e.g. What software runtime is Server A using?"
                className="w-full rounded-xl border border-slate-800 bg-slate-950 py-2.5 pr-3 pl-9 text-xs text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
              />
            </div>
            <button
              type="submit"
              disabled={semanticLoading || !semanticQuery.trim()}
              className="rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-5 py-2.5 text-xs font-medium text-white disabled:opacity-50"
            >
              {semanticLoading ? 'Searching...' : 'Semantic Search'}
            </button>
          </form>

          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
            <button
              type="button"
              onClick={() =>
                setSemanticQuery('What software runtime is Server A using?')
              }
              className="rounded-lg border border-slate-800 bg-slate-900 px-2.5 py-1 text-cyan-300 hover:border-cyan-500/40"
            >
              Try: "What software runtime is Server A using?"
            </button>
            <span className="inline-flex items-center gap-1.5 text-amber-300/90">
              <Info className="h-3.5 w-3.5" aria-hidden="true" />
              Similarity indicates semantic closeness only — not factual truth (historical/disputed records may match).
            </span>
          </div>
          {semanticMeta && (
            <p className="font-mono text-[11px] text-slate-500">
              Model: {semanticMeta.model_name} ({semanticMeta.dimension}d) ·{' '}
              {semanticMeta.processing_time_ms} ms
            </p>
          )}
        </section>
      )}

      {error && (
        <div className="flex items-start gap-2.5 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-xs text-rose-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <section className="space-y-4 xl:col-span-2">
          {searchMode === 'keyword' ? (
            <>
              {loading ? (
                <div className="rounded-2xl border border-slate-800/80 bg-[#0b1120]/90 p-8 text-center text-sm text-slate-400">
                  Loading memories from Neo4j...
                </div>
              ) : memories.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-slate-800 bg-[#0b1120]/80 p-10 text-center">
                  <Database className="mx-auto h-8 w-8 text-slate-600" aria-hidden="true" />
                  <p className="mt-3 text-sm font-medium text-slate-300">
                    No memory records match your query
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    Create a memory via Add Memory, adjust filters, or load the synthetic
                    seed dataset.
                  </p>
                </div>
              ) : viewMode === 'table' ? (
                <DataTable
                  loading={loading}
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
                  columns={[
                    {
                      key: 'memory_id',
                      label: 'Memory ID',
                      sortable: true,
                      render: (m) => (
                        <span className="font-mono text-[11px] font-medium text-cyan-300">
                          {m.memory_id}
                        </span>
                      ),
                    },
                    {
                      key: 'entity',
                      label: 'Entity',
                      sortable: true,
                      render: (m) => <span className="font-semibold text-white">{m.entity}</span>,
                    },
                    {
                      key: 'property',
                      label: 'Property',
                      sortable: true,
                      render: (m) => <span className="font-mono text-blue-300">{m.property}</span>,
                    },
                    {
                      key: 'value',
                      label: 'Value',
                      render: (m) => (
                        <span className="max-w-[160px] truncate font-mono text-slate-200 inline-block">
                          {m.value}
                        </span>
                      ),
                    },
                    {
                      key: 'context',
                      label: 'Context',
                      render: (m) => (
                        <span className="text-purple-300">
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
                      key: 'confidence',
                      label: 'Strength',
                      sortable: true,
                      render: (m) => <ConfidenceIndicator score={m.confidence} compact />,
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
                      key: 'valid_from',
                      label: 'Validity',
                      sortable: true,
                      render: (m) => (
                        <span className="whitespace-nowrap font-mono text-[11px] text-slate-400">
                          {m.valid_from || '—'} → {m.valid_until || '∞'}
                        </span>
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
                            className="rounded border border-[#253247] bg-[#080f1e] px-2 py-0.5 text-[11px] text-cyan-300 hover:border-cyan-500/40"
                          >
                            Inspect
                          </button>
                          <Link
                            to={`/graph?entity_id=${encodeURIComponent(m.entity_id || '')}`}
                            onClick={(e) => e.stopPropagation()}
                            className="rounded border border-[#253247] bg-[#080f1e] px-2 py-0.5 text-[11px] text-slate-300 hover:border-cyan-500/40"
                          >
                            Graph
                          </Link>
                        </div>
                      ),
                    },
                  ]}
                  rows={[...memories].sort((a, b) => {
                    const av = String(a[sortKey] ?? '');
                    const bv = String(b[sortKey] ?? '');
                    return sortDir === 'asc' ? av.localeCompare(bv) : bv.localeCompare(av);
                  })}
                />
              ) : (
                <div className="space-y-3">
                  {memories.map((mem) => {
                    const isSelected = selected?.memory_id === mem.memory_id;
                    const isSynthetic = Boolean(
                      mem.metadata?.synthetic || (mem.tags || []).includes('synthetic')
                    );
                    return (
                      <button
                        key={mem.memory_id}
                        type="button"
                        onClick={() => inspectMemory(mem)}
                        className={`w-full rounded-xl border p-4 text-left transition ${
                          isSelected
                            ? 'border-cyan-500/50 bg-[#0f192f]'
                            : 'border-slate-800/80 bg-[#0b1120]/90 hover:border-slate-700'
                        }`}
                      >
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div className="space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="font-mono text-[11px] text-cyan-300">
                                {mem.memory_id}
                              </span>
                              <span className="text-sm font-semibold text-white">
                                {mem.entity}
                              </span>
                              <span className="text-xs text-slate-500">·</span>
                              <span className="font-mono text-xs text-blue-300">
                                {mem.property} = {mem.value}
                              </span>
                              {isSynthetic && (
                                <span className="rounded border border-purple-500/30 bg-purple-500/10 px-1.5 py-0.5 text-[10px] font-medium text-purple-300">
                                  Demo / Synthetic
                                </span>
                              )}
                            </div>
                            <p className="text-xs text-slate-300">{mem.raw_text}</p>
                          </div>
                          <MemoryStatusBadge status={mem.status} size="sm" />
                        </div>

                        <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-slate-400">
                          <span className="text-purple-300">
                            Context: {formatContextSummary(mem.context)}
                          </span>
                          <span>Source: {mem.source_name || mem.source_id}</span>
                          <span className="font-mono">
                            v{mem.version} · {mem.valid_from || '—'} →{' '}
                            {mem.valid_until || '∞'}
                          </span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}

              {total > limit && (
                <div className="flex items-center justify-between rounded-xl border border-slate-800/80 bg-[#0b1120]/90 px-4 py-3 text-xs text-slate-400">
                  <span>
                    Page {page + 1} of {totalPages}
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={page === 0}
                      onClick={() => setPage((p) => Math.max(0, p - 1))}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1 text-slate-200 disabled:opacity-40"
                    >
                      <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                      Prev
                    </button>
                    <button
                      type="button"
                      disabled={(page + 1) * limit >= total}
                      onClick={() => setPage((p) => p + 1)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1 text-slate-200 disabled:opacity-40"
                    >
                      Next
                      <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </div>
              )}
            </>
          ) : semanticLoading ? (
            <div className="rounded-2xl border border-slate-800/80 bg-[#0b1120]/90 p-8 text-center text-sm text-slate-400">
              Generating query embedding & searching ChromaDB + Neo4j...
            </div>
          ) : semanticHits.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-800 bg-[#0b1120]/80 p-10 text-center">
              <Sparkles className="mx-auto h-8 w-8 text-slate-600" aria-hidden="true" />
              <p className="mt-3 text-sm font-medium text-slate-300">
                Enter a semantic query above
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Ensure embeddings are indexed (via AI confirmation or backfill) to match
                records semantically.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {semanticHits.map((hit) => {
                const mem = hit.memory;
                const isSelected = selected?.memory_id === mem.memory_id;
                const isSynthetic = Boolean(
                  mem.metadata?.synthetic || (mem.tags || []).includes('synthetic')
                );
                return (
                  <div
                    key={mem.memory_id}
                    className={`rounded-xl border p-4 transition ${
                      isSelected
                        ? 'border-cyan-500/50 bg-[#0f192f]'
                        : 'border-slate-800/80 bg-[#0b1120]/90'
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="rounded border border-cyan-500/30 bg-cyan-500/10 px-2 py-0.5 font-mono text-[11px] text-cyan-300">
                            Similarity: {Number(hit.semantic_similarity).toFixed(4)}
                          </span>
                          <span className="font-mono text-[11px] text-slate-400">
                            {mem.memory_id}
                          </span>
                          <span className="text-sm font-semibold text-white">
                            {mem.entity} · {mem.property} = {mem.value}
                          </span>
                          {isSynthetic && (
                            <span className="rounded border border-purple-500/30 bg-purple-500/10 px-1.5 py-0.5 text-[10px] font-medium text-purple-300">
                              Demo / Synthetic
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-slate-300">{mem.raw_text}</p>
                      </div>
                      <MemoryStatusBadge status={mem.status} size="sm" />
                    </div>

                    <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/70 pt-2.5 text-[11px] text-slate-400">
                      <div className="flex flex-wrap gap-3">
                        <span className="text-purple-300">
                          Context: {formatContextSummary(mem.context)}
                        </span>
                        <span>Source: {mem.source_name || mem.source_id}</span>
                        <span className="font-mono">
                          {mem.valid_from || '—'} → {mem.valid_until || '∞'}
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => inspectMemory(mem)}
                          className="rounded-lg border border-slate-700 px-2.5 py-1 text-slate-200 hover:border-cyan-500/40"
                        >
                          Details
                        </button>
                        <Link
                          to="/graph"
                          className="inline-flex items-center gap-1 rounded-lg border border-blue-500/30 bg-blue-500/10 px-2.5 py-1 text-blue-300"
                        >
                          <Share2 className="h-3 w-3" aria-hidden="true" />
                          Graph
                        </Link>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>

        {/* Details, Provenance, History & Actions */}
        <aside className="rounded-2xl border border-slate-800/80 bg-[#0b1120]/95 p-5">
          {!selected ? (
            <div className="py-12 text-center text-xs text-slate-400">
              Select a memory record to inspect provenance, version history, and audit
              events.
            </div>
          ) : (
            <div className="space-y-5">
              <div className="flex items-start justify-between gap-2 border-b border-slate-800/80 pb-3">
                <div>
                  <span className="font-mono text-xs text-cyan-300">
                    {selected.memory_id}
                  </span>
                  <h2 className="text-base font-semibold text-white">
                    {selected.entity} · {selected.property}
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={() => setSelected(null)}
                  className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </button>
              </div>

              {actionError && (
                <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-200">
                  {actionError}
                </div>
              )}

              <div className="space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Status</span>
                  <MemoryStatusBadge status={selected.status} size="sm" />
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-400">Value ({selected.data_type})</span>
                  <span className="font-mono text-white">{selected.value}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-400">Context</span>
                  <span className="text-purple-300">
                    {formatContextSummary(selected.context)}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-400">Validity</span>
                  <span className="font-mono text-slate-200">
                    {selected.valid_from || '—'} → {selected.valid_until || '∞'}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-400">Confidence</span>
                  <span className="font-mono text-slate-300">
                    {selected.confidence ?? 'null (Phase 4)'}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-400">Vector Index</span>
                  <span className="font-mono text-amber-300">
                    {selected.vector_status}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-400">Record Origin</span>
                  <span className="font-mono text-slate-200">
                    {selected.metadata?.synthetic || (selected.tags || []).includes('synthetic')
                      ? 'Demo / Synthetic'
                      : 'User Created'}
                  </span>
                </div>
              </div>

              <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3.5 text-xs">
                <div className="mb-2 flex items-center gap-1.5 font-semibold text-cyan-300">
                  <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                  Source Provenance
                </div>
                <p className="text-white">{selected.source_name || selected.source_id}</p>
                <p className="mt-1 text-slate-400">
                  {selected.source_type} ·{' '}
                  {selected.source_verified ? 'Verified' : 'Unverified'} · Reliability:{' '}
                  {selected.source_reliability ?? 'N/A'}
                </p>
              </div>

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={selected.status === 'archived' || actionBusy}
                  onClick={() => {
                    setEditingMeta((v) => !v);
                    setSuperseding(false);
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-cyan-500/40 disabled:opacity-40"
                >
                  <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                  Edit Metadata
                </button>
                <button
                  type="button"
                  disabled={
                    ['archived', 'historical', 'rejected'].includes(selected.status) ||
                    actionBusy
                  }
                  onClick={() => {
                    setSuperseding((v) => !v);
                    setEditingMeta(false);
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-blue-500/30 bg-blue-500/10 px-3 py-1.5 text-xs font-medium text-blue-300 hover:bg-blue-500/20 disabled:opacity-40"
                >
                  <GitCommitHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
                  Supersede
                </button>
                <button
                  type="button"
                  disabled={selected.status === 'archived' || actionBusy}
                  onClick={handleArchive}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-300 hover:bg-rose-500/20 disabled:opacity-40"
                >
                  <Archive className="h-3.5 w-3.5" aria-hidden="true" />
                  Archive
                </button>
              </div>

              {editingMeta && (
                <form
                  onSubmit={handleSaveMetadata}
                  className="space-y-2.5 rounded-xl border border-cyan-500/30 bg-slate-950/70 p-3.5 text-xs"
                >
                  <p className="font-medium text-cyan-300">Edit Tags</p>
                  <input
                    value={editTags}
                    onChange={(e) => setEditTags(e.target.value)}
                    placeholder="Comma-separated tags"
                    className="w-full rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-white"
                  />
                  <input
                    required
                    value={editReason}
                    onChange={(e) => setEditReason(e.target.value)}
                    placeholder="Audit reason"
                    className="w-full rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-white"
                  />
                  <button
                    type="submit"
                    disabled={actionBusy}
                    className="w-full rounded-lg bg-cyan-600 py-1.5 font-medium text-white hover:bg-cyan-500"
                  >
                    Save Metadata
                  </button>
                </form>
              )}

              {superseding && (
                <form
                  onSubmit={handleSupersede}
                  className="space-y-2.5 rounded-xl border border-blue-500/30 bg-slate-950/70 p-3.5 text-xs"
                >
                  <p className="font-medium text-blue-300">
                    Create Superseding Version
                  </p>
                  <input
                    required
                    value={supersedeForm.value}
                    onChange={(e) =>
                      setSupersedeForm((p) => ({ ...p, value: e.target.value }))
                    }
                    placeholder="New value"
                    className="w-full rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-white"
                  />
                  <input
                    required
                    value={supersedeForm.raw_text}
                    onChange={(e) =>
                      setSupersedeForm((p) => ({ ...p, raw_text: e.target.value }))
                    }
                    placeholder="New statement"
                    className="w-full rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-white"
                  />
                  <input
                    required
                    type="date"
                    value={supersedeForm.valid_from}
                    onChange={(e) =>
                      setSupersedeForm((p) => ({ ...p, valid_from: e.target.value }))
                    }
                    className="w-full rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-white"
                  />
                  <select
                    value={supersedeForm.source_id}
                    onChange={(e) =>
                      setSupersedeForm((p) => ({ ...p, source_id: e.target.value }))
                    }
                    className="w-full rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-white"
                  >
                    {sources.map((src) => (
                      <option key={src.source_id} value={src.source_id}>
                        {src.source_name}
                      </option>
                    ))}
                  </select>
                  <input
                    required
                    value={supersedeForm.reason}
                    onChange={(e) =>
                      setSupersedeForm((p) => ({ ...p, reason: e.target.value }))
                    }
                    placeholder="Audit reason"
                    className="w-full rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-white"
                  />
                  <button
                    type="submit"
                    disabled={actionBusy}
                    className="w-full rounded-lg bg-blue-600 py-1.5 font-medium text-white hover:bg-blue-500"
                  >
                    Confirm Supersede
                  </button>
                </form>
              )}

              <div className="space-y-3 border-t border-slate-800/80 pt-4 text-xs">
                <div className="flex items-center gap-1.5 font-semibold text-white">
                  <History className="h-3.5 w-3.5 text-purple-400" aria-hidden="true" />
                  Version Chain ({history?.versions?.length || 1})
                </div>
                {detailLoading ? (
                  <p className="text-slate-500">Loading history...</p>
                ) : (
                  <div className="space-y-2">
                    {(history?.versions || [selected]).map((ver) => (
                      <div
                        key={ver.memory_id}
                        className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/50 px-3 py-2"
                      >
                        <div>
                          <span className="font-mono text-cyan-300">
                            v{ver.version} ({ver.memory_id})
                          </span>
                          <p className="text-slate-300">
                            {ver.value} · {ver.valid_from || '—'} →{' '}
                            {ver.valid_until || '∞'}
                          </p>
                        </div>
                        <MemoryStatusBadge status={ver.status} size="sm" />
                      </div>
                    ))}
                  </div>
                )}

                <div className="pt-2 font-semibold text-white">
                  Audit Events ({events.length})
                </div>
                <div className="max-h-44 space-y-1.5 overflow-y-auto pr-1">
                  {events.map((ev) => (
                    <div
                      key={ev.event_id}
                      className="rounded-lg border border-slate-800/70 bg-slate-950/40 p-2"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-[10px] text-cyan-300">
                          {ev.action}
                        </span>
                        <span className="font-mono text-[10px] text-slate-500">
                          {formatDateTime(ev.timestamp)}
                        </span>
                      </div>
                      <p className="mt-0.5 text-[11px] text-slate-400">{ev.reason}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
