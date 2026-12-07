import { useCallback, useEffect, useMemo, useState } from 'react';
import { AlertCircle, GitBranch, Link2, RefreshCw, X } from 'lucide-react';
import KnowledgeGraphCanvas from '../KnowledgeGraphCanvas';
import SearchInput from '../common/SearchInput';
import {
  createDependency,
  fetchEntities,
  fetchGraph,
} from '../../services/memoryService';
import { sanitizeClientError } from '../../utils/formatters';

export default function ExplorerGraphView({
  initialEntityId = '',
  systemState,
}) {
  const [rawGraph, setRawGraph] = useState({ nodes: [], edges: [] });
  const [entities, setEntities] = useState([]);
  const [selectedEntityId, setSelectedEntityId] = useState(initialEntityId);
  const [visibleTypes, setVisibleTypes] = useState({
    Entity: true,
    Memory: true,
    Source: true,
    Context: true,
    Conflict: true,
    MemoryDecision: true,
  });
  const [relationshipFilter, setRelationshipFilter] = useState('ALL');
  const [nodeSearch, setNodeSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedNode, setSelectedNode] = useState(null);

  const [showDepForm, setShowDepForm] = useState(false);
  const [depForm, setDepForm] = useState({
    source_entity_id: '',
    target_entity_id: '',
    description: '',
  });
  const [depError, setDepError] = useState(null);
  const [depBusy, setDepBusy] = useState(false);

  const loadGraph = useCallback(async (entityFilter = '') => {
    setLoading(true);
    setError(null);
    try {
      const [graphRes, entRes] = await Promise.all([
        fetchGraph(entityFilter || null),
        fetchEntities({ limit: 100 }),
      ]);
      setRawGraph(graphRes);
      const entItems = entRes.items || [];
      setEntities(entItems);
      if (entItems.length >= 2) {
        setDepForm((prev) => ({
          source_entity_id: prev.source_entity_id || entItems[0].entity_id,
          target_entity_id: prev.target_entity_id || entItems[1].entity_id,
          description: prev.description,
        }));
      }
    } catch (err) {
      setRawGraph({ nodes: [], edges: [] });
      setError(sanitizeClientError(err, 'Unable to load knowledge graph.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setSelectedEntityId(initialEntityId);
  }, [initialEntityId]);

  useEffect(() => {
    loadGraph(selectedEntityId);
  }, [loadGraph, selectedEntityId]);

  const filteredGraph = useMemo(() => {
    const q = nodeSearch.trim().toLowerCase();
    const allowedNodes = (rawGraph.nodes || [])
      .filter((n) => {
        if (visibleTypes[n.node_type] === false) return false;
        if (q) {
          const hay = `${n.id} ${n.label || ''} ${n.node_type || ''}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      })
      .slice(0, 200);
    const allowedIds = new Set(allowedNodes.map((n) => n.id));
    const allowedEdges = (rawGraph.edges || []).filter((e) => {
      if (!allowedIds.has(e.source) || !allowedIds.has(e.target)) return false;
      if (
        relationshipFilter !== 'ALL' &&
        String(e.relationship_type || e.label || '').toUpperCase() !== relationshipFilter
      ) {
        return false;
      }
      return true;
    });
    return { nodes: allowedNodes, edges: allowedEdges };
  }, [rawGraph, visibleTypes, relationshipFilter, nodeSearch]);

  async function handleCreateDependency(e) {
    e.preventDefault();
    setDepError(null);
    setDepBusy(true);
    try {
      await createDependency(depForm.source_entity_id, {
        target_entity_id: depForm.target_entity_id,
        description: depForm.description.trim() || null,
      });
      setShowDepForm(false);
      setDepForm((p) => ({ ...p, description: '' }));
      await Promise.all([
        loadGraph(selectedEntityId),
        systemState?.refreshDashboard?.(),
      ]);
    } catch (err) {
      setDepError(sanitizeClientError(err, 'Failed to create dependency.'));
    } finally {
      setDepBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="mm-card flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="flex flex-wrap items-center gap-2.5">
          <SearchInput
            value={nodeSearch}
            onDebouncedChange={setNodeSearch}
            placeholder="Search graph..."
            ariaLabel="Search graph nodes"
            className="w-48"
          />

          <select
            value={selectedEntityId}
            onChange={(e) => setSelectedEntityId(e.target.value)}
            aria-label="Entity scope"
            className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-xs font-medium text-[#1C201C]"
          >
            <option value="">All Entities</option>
            {entities.map((ent) => (
              <option key={ent.entity_id} value={ent.entity_id}>
                {ent.canonical_name} ({ent.memory_count})
              </option>
            ))}
          </select>

          <select
            value={relationshipFilter}
            onChange={(e) => setRelationshipFilter(e.target.value)}
            aria-label="Filter graph relationships"
            className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-xs font-medium text-[#1C201C]"
          >
            <option value="ALL">All Relationships</option>
            <option value="HAS_MEMORY">Has Memory</option>
            <option value="SUPERSEDES">Supersedes</option>
            <option value="CONTRADICTS">Contradicts</option>
            <option value="DEPENDS_ON">Depends On</option>
            <option value="SUPPORTS">Supports</option>
            <option value="DERIVED_FROM">Derived From</option>
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowDepForm((v) => !v)}
            disabled={entities.length < 2}
            className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold disabled:opacity-45"
          >
            <Link2 className="h-3.5 w-3.5 text-[#625BF6]" />
            Add Dependency
          </button>
          <button
            type="button"
            onClick={() => loadGraph(selectedEntityId)}
            disabled={loading}
            className="mm-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold disabled:opacity-45"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* Node type toggles */}
      <div className="flex flex-wrap items-center gap-1.5">
        {Object.keys(visibleTypes).map((nodeType) => (
          <button
            key={nodeType}
            type="button"
            onClick={() =>
              setVisibleTypes((prev) => ({ ...prev, [nodeType]: !prev[nodeType] }))
            }
            className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition ${
              visibleTypes[nodeType]
                ? 'border-[#625BF6]/30 bg-[#625BF6]/10 text-[#4338CA]'
                : 'border-[#1C201C]/10 bg-white text-[#6B726B]'
            }`}
          >
            {nodeType === 'MemoryDecision' ? 'Decisions' : nodeType}
          </button>
        ))}
      </div>

      {showDepForm && (
        <form
          onSubmit={handleCreateDependency}
          className="mm-card grid grid-cols-1 gap-3 border-[#625BF6]/30 p-4 md:grid-cols-4"
        >
          {depError && <p className="text-xs text-[#9F361C] md:col-span-4">{depError}</p>}
          <select
            value={depForm.source_entity_id}
            onChange={(e) => setDepForm((p) => ({ ...p, source_entity_id: e.target.value }))}
            className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-xs"
          >
            {entities.map((ent) => (
              <option key={ent.entity_id} value={ent.entity_id}>
                From: {ent.canonical_name}
              </option>
            ))}
          </select>
          <select
            value={depForm.target_entity_id}
            onChange={(e) => setDepForm((p) => ({ ...p, target_entity_id: e.target.value }))}
            className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-xs"
          >
            {entities.map((ent) => (
              <option key={ent.entity_id} value={ent.entity_id}>
                Depends on: {ent.canonical_name}
              </option>
            ))}
          </select>
          <input
            value={depForm.description}
            onChange={(e) => setDepForm((p) => ({ ...p, description: e.target.value }))}
            placeholder="Optional description"
            className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-xs"
          />
          <button
            type="submit"
            disabled={depBusy}
            className="mm-btn-primary inline-flex items-center justify-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold"
          >
            <GitBranch className="h-3.5 w-3.5" />
            {depBusy ? 'Linking...' : 'Link Dependency'}
          </button>
        </form>
      )}

      {error && (
        <div className="flex items-start gap-2.5 rounded-xl border border-[#E76F51]/40 bg-orange-50 p-4 text-xs text-[#9F361C]">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E76F51]" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="xl:col-span-9">
          {loading ? (
            <div className="mm-card flex h-[500px] items-center justify-center text-sm text-[#6B726B]">
              Loading knowledge graph...
            </div>
          ) : (
            <KnowledgeGraphCanvas
              graph={filteredGraph}
              heightClass="h-[520px]"
              onSelectNode={setSelectedNode}
              resetKey={`explorer-${selectedEntityId}-${relationshipFilter}`}
              emptyMessage="No graph relationships available. Add memories to build the knowledge graph."
            />
          )}
        </div>

        <aside className="mm-card p-4 xl:col-span-3">
          <div className="flex items-center justify-between border-b border-[#1C201C]/10 pb-2.5">
            <h3 className="font-heading text-sm font-bold text-[#1C201C]">Node Details</h3>
            {selectedNode && (
              <button
                type="button"
                onClick={() => setSelectedNode(null)}
                className="rounded p-0.5 text-[#6B726B] hover:text-[#1C201C]"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>
          {!selectedNode ? (
            <p className="mt-4 text-xs text-[#6B726B]">
              Click any node on the canvas to view its stored properties.
            </p>
          ) : (
            <div className="mt-3 space-y-3 text-xs">
              <div>
                <span className="rounded-md bg-[#625BF6]/10 px-2 py-0.5 text-[11px] font-semibold text-[#625BF6]">
                  {selectedNode.node_type}
                </span>
                <p className="mt-1.5 font-heading text-sm font-bold text-[#1C201C]">
                  {selectedNode.label}
                </p>
              </div>
              <dl className="max-h-[400px] space-y-2 overflow-y-auto pr-1">
                {Object.entries(selectedNode.properties || {}).map(([k, v]) => (
                  <div
                    key={k}
                    className="rounded-lg border border-[#1C201C]/10 bg-[#F8F8F5] p-2.5"
                  >
                    <dt className="text-[10px] font-semibold uppercase tracking-wider text-[#6B726B]">
                      {k.replace(/_/g, ' ')}
                    </dt>
                    <dd className="mt-0.5 break-words font-mono text-[11px] text-[#1C201C]">
                      {typeof v === 'object' && v !== null
                        ? JSON.stringify(v)
                        : String(v ?? '—')}
                    </dd>
                  </div>
                ))}
              </dl>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
