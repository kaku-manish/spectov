import { useCallback, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Background,
  Controls,
  MarkerType,
  MiniMap,
  ReactFlow,
  useEdgesState,
  useNodesState,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import {
  AlertCircle,
  GitBranch,
  Link2,
  RefreshCw,
  Share2,
  X,
} from 'lucide-react';
import PageHeader from '../components/PageHeader';
import GraphLegend from '../components/common/GraphLegend';
import SearchInput from '../components/common/SearchInput';
import {
  createDependency,
  fetchEntities,
  fetchGraph,
} from '../services/memoryService';
import { getMemoryStatusTheme, sanitizeClientError } from '../utils/formatters';

function getNodeVisualStyle(apiNode) {
  if (apiNode.node_type === 'Entity') {
    return {
      bg: '#202420',
      border: '#202420',
      tagBg: '#D5F24B',
      tagText: '#202420',
      titleColor: '#F7F7F2',
      tag: 'Entity',
    };
  }
  if (apiNode.node_type === 'Memory') {
    const theme = getMemoryStatusTheme(apiNode.status);
    return {
      bg: theme.nodeBg,
      border: theme.nodeBorder,
      tagBg: '#FFFFFF',
      tagText: theme.nodeText,
      titleColor: '#202420',
      tag: `Memory · ${theme.label}`,
    };
  }
  if (apiNode.node_type === 'Context') {
    return {
      bg: '#EEF0FF',
      border: '#625BF6',
      tagBg: '#625BF6',
      tagText: '#FFFFFF',
      titleColor: '#202420',
      tag: 'Context',
    };
  }
  if (apiNode.node_type === 'Source') {
    return {
      bg: '#FFFFFF',
      border: '#202420',
      tagBg: '#EFEFE8',
      tagText: '#202420',
      titleColor: '#202420',
      tag: 'Source',
    };
  }
  if (apiNode.node_type === 'Conflict') {
    return {
      bg: '#FDF0EC',
      border: '#E76F51',
      tagBg: '#E76F51',
      tagText: '#FFFFFF',
      titleColor: '#8C2D15',
      tag: 'Conflict',
    };
  }
  if (apiNode.node_type === 'MemoryDecision') {
    return {
      bg: '#F4F3FF',
      border: '#625BF6',
      tagBg: '#D5F24B',
      tagText: '#202420',
      titleColor: '#202420',
      tag: `Decision (${apiNode.properties?.recommended_action || 'FLAG'})`,
    };
  }
  return {
    bg: '#FFFFFF',
    border: '#5C635C',
    tagBg: '#EFEFE8',
    tagText: '#202420',
    titleColor: '#202420',
    tag: apiNode.node_type,
  };
}

function getEdgeStyle(relType) {
  switch (relType) {
    case 'SUPERSEDES':
      return { stroke: '#625BF6', strokeWidth: 2, animated: true };
    case 'CONTRADICTS':
    case 'INVOLVES':
      return { stroke: '#E76F51', strokeWidth: 2.2, strokeDasharray: '5 4' };
    case 'DEPENDS_ON':
      return { stroke: '#3F37C9', strokeWidth: 2.2 };
    case 'VALID_IN':
      return { stroke: '#625BF6', strokeWidth: 1.5 };
    case 'DERIVED_FROM':
      return { stroke: '#202420', strokeWidth: 1.4 };
    case 'SUPPORTS':
      return { stroke: '#15803D', strokeWidth: 1.8 };
    case 'EVALUATED':
    case 'BASED_ON':
      return { stroke: '#625BF6', strokeWidth: 1.6, strokeDasharray: '4 3' };
    case 'RESULTED_IN':
    case 'RESOLVED':
      return { stroke: '#15803D', strokeWidth: 2, animated: true };
    default:
      return { stroke: '#5C635C', strokeWidth: 1.5 };
  }
}

function layoutGraphNodes(rawNodes) {
  const columns = {
    Entity: 0,
    Memory: 1,
    Context: 2,
    Source: 3,
    Conflict: 4,
    MemoryDecision: 5,
  };
  const counters = {
    Entity: 0,
    Memory: 0,
    Context: 0,
    Source: 0,
    Conflict: 0,
    MemoryDecision: 0,
  };

  return rawNodes.map((n) => {
    const col = columns[n.node_type] ?? 2;
    const rowIdx = counters[n.node_type] ?? 0;
    counters[n.node_type] = rowIdx + 1;

    const visual = getNodeVisualStyle(n);
    const x = 60 + col * 290;
    const y = 60 + rowIdx * 118;

    return {
      id: n.id,
      position: { x, y },
      data: {
        label: (
          <div className="space-y-1.5 text-left">
            <span
              className="inline-block rounded px-1.5 py-0.5 font-mono text-[9px] font-bold uppercase tracking-wider"
              style={{ backgroundColor: visual.tagBg, color: visual.tagText }}
            >
              {visual.tag}
            </span>
            <div
              className="truncate font-heading text-xs font-bold"
              style={{ color: visual.titleColor }}
              title={n.label}
            >
              {n.label}
            </div>
          </div>
        ),
        rawNode: n,
      },
      style: {
        background: visual.bg,
        border: `1.5px solid ${visual.border}`,
        borderRadius: 12,
        padding: '10px 12px',
        width: 230,
        boxShadow: '2px 2px 0px rgba(32, 36, 32, 0.14)',
      },
    };
  });
}

export default function MemoryGraphPage({ systemState }) {
  const [searchParams] = useSearchParams();
  const [rawGraph, setRawGraph] = useState({ nodes: [], edges: [] });
  const [entities, setEntities] = useState([]);
  const [selectedEntityId, setSelectedEntityId] = useState(
    () => searchParams.get('entity_id') || ''
  );
  const [visibleTypes, setVisibleTypes] = useState({
    Entity: true,
    Memory: true,
    Source: true,
    Context: true,
    Conflict: true,
    MemoryDecision: true,
  });
  const [memoryStatusFilter, setMemoryStatusFilter] = useState('ALL');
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

  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);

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
      setError(
        sanitizeClientError(
          err,
          'Unable to load knowledge graph from Neo4j.'
        )
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const paramEntity = searchParams.get('entity_id') || '';
    if (paramEntity) {
      setSelectedEntityId(paramEntity);
    }
  }, [searchParams]);

  useEffect(() => {
    loadGraph(selectedEntityId);
  }, [loadGraph, selectedEntityId]);

  const filteredGraph = useMemo(() => {
    const q = nodeSearch.trim().toLowerCase();
    const allowedNodes = (rawGraph.nodes || [])
      .filter((n) => {
        if (visibleTypes[n.node_type] === false) return false;
        if (
          n.node_type === 'Memory' &&
          memoryStatusFilter !== 'ALL' &&
          n.status !== memoryStatusFilter
        ) {
          return false;
        }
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
  }, [rawGraph, visibleTypes, memoryStatusFilter, relationshipFilter, nodeSearch]);

  useEffect(() => {
    const laidOutNodes = layoutGraphNodes(filteredGraph.nodes);
    const rfEdges = filteredGraph.edges.map((e) => {
      const style = getEdgeStyle(e.relationship_type);
      return {
        id: e.id,
        source: e.source,
        target: e.target,
        label: e.label,
        animated: Boolean(style.animated),
        style: {
          stroke: style.stroke,
          strokeWidth: style.strokeWidth,
          strokeDasharray: style.strokeDasharray,
        },
        labelStyle: {
          fill: '#202420',
          fontSize: 10,
          fontWeight: 700,
          fontFamily: 'JetBrains Mono',
        },
        labelBgStyle: { fill: '#FFFFFF', fillOpacity: 0.92 },
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: style.stroke,
        },
      };
    });
    setNodes(laidOutNodes);
    setEdges(rfEdges);
  }, [filteredGraph, setNodes, setEdges]);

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
    <div className="space-y-5">
      <PageHeader
        title="Memory Graph"
        subtitle="Interactive Neo4j knowledge graph of entities, memory versions, sources, contexts, dependencies, and conflicts."
        badge={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#202420] bg-[#D5F24B] px-3 py-1 font-mono text-xs font-bold text-[#202420]">
            <Share2 className="h-3.5 w-3.5" aria-hidden="true" />
            {filteredGraph.nodes.length} nodes · {filteredGraph.edges.length} edges
          </span>
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setShowDepForm((v) => !v)}
              disabled={entities.length < 2}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#202420] bg-[#625BF6] px-3.5 py-2 text-xs font-bold text-white shadow-[2px_2px_0px_0px_#202420] hover:bg-[#524BE5] disabled:opacity-40"
            >
              <Link2 className="h-3.5 w-3.5" aria-hidden="true" />
              Add Dependency
            </button>
            <button
              type="button"
              onClick={() => loadGraph(selectedEntityId)}
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#202420]/25 bg-white px-3.5 py-2 text-xs font-semibold text-[#202420] hover:bg-[#D5F24B] disabled:opacity-50"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`}
                aria-hidden="true"
              />
              Refresh Graph
            </button>
          </div>
        }
      />

      <section className="atlas-card flex flex-wrap items-center justify-between gap-4 p-4">
        <div className="flex flex-wrap items-center gap-3">
          <SearchInput
            value={nodeSearch}
            onDebouncedChange={setNodeSearch}
            placeholder="Search node label or ID..."
            ariaLabel="Search graph nodes"
            className="w-52"
          />

          <label className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#5C635C]">
            Entity Scope:
          </label>
          <select
            value={selectedEntityId}
            onChange={(e) => setSelectedEntityId(e.target.value)}
            className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-1.5 text-xs font-medium text-[#202420] focus:border-[#625BF6] focus:outline-none"
          >
            <option value="">All Entities (Full Graph)</option>
            {entities.map((ent) => (
              <option key={ent.entity_id} value={ent.entity_id}>
                {ent.canonical_name} ({ent.memory_count})
              </option>
            ))}
          </select>

          <label className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#5C635C]">
            Relationship:
          </label>
          <select
            value={relationshipFilter}
            onChange={(e) => setRelationshipFilter(e.target.value)}
            aria-label="Filter graph relationships"
            className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-1.5 text-xs font-medium text-[#202420] focus:border-[#625BF6] focus:outline-none"
          >
            <option value="ALL">All Edges</option>
            <option value="HAS_MEMORY">HAS_MEMORY</option>
            <option value="SUPERSEDES">SUPERSEDES</option>
            <option value="CONTRADICTS">CONTRADICTS</option>
            <option value="SUPPORTS">SUPPORTS</option>
            <option value="DEPENDS_ON">DEPENDS_ON</option>
            <option value="DERIVED_FROM">DERIVED_FROM</option>
            <option value="VALID_IN">VALID_IN</option>
          </select>

          <label className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#5C635C]">
            Memory Status:
          </label>
          <select
            value={memoryStatusFilter}
            onChange={(e) => setMemoryStatusFilter(e.target.value)}
            className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-1.5 text-xs font-medium text-[#202420] focus:border-[#625BF6] focus:outline-none"
          >
            <option value="ALL">All Statuses</option>
            <option value="current">current</option>
            <option value="historical">historical</option>
            <option value="pending_review">pending_review</option>
            <option value="disputed">disputed</option>
            <option value="scheduled">scheduled</option>
            <option value="rejected">rejected</option>
            <option value="archived">archived</option>
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {Object.keys(visibleTypes).map((nodeType) => (
            <button
              key={nodeType}
              type="button"
              onClick={() =>
                setVisibleTypes((prev) => ({ ...prev, [nodeType]: !prev[nodeType] }))
              }
              className={`rounded-lg border px-2.5 py-1 font-mono text-[11px] font-semibold transition ${
                visibleTypes[nodeType]
                  ? 'border-[#202420] bg-[#D5F24B] text-[#202420]'
                  : 'border-[#202420]/15 bg-[#EFEFE8] text-[#6C726B]'
              }`}
            >
              {nodeType}
            </button>
          ))}
        </div>
      </section>

      {showDepForm && (
        <form
          onSubmit={handleCreateDependency}
          className="atlas-card grid grid-cols-1 gap-3 border-[#625BF6]/40 p-4 md:grid-cols-4"
        >
          {depError && (
            <p className="text-xs font-medium text-[#9F361C] md:col-span-4">{depError}</p>
          )}
          <select
            value={depForm.source_entity_id}
            onChange={(e) =>
              setDepForm((p) => ({ ...p, source_entity_id: e.target.value }))
            }
            className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-2 text-xs text-[#202420]"
          >
            {entities.map((ent) => (
              <option key={ent.entity_id} value={ent.entity_id}>
                Source: {ent.canonical_name}
              </option>
            ))}
          </select>

          <select
            value={depForm.target_entity_id}
            onChange={(e) =>
              setDepForm((p) => ({ ...p, target_entity_id: e.target.value }))
            }
            className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-2 text-xs text-[#202420]"
          >
            {entities.map((ent) => (
              <option key={ent.entity_id} value={ent.entity_id}>
                Depends On: {ent.canonical_name}
              </option>
            ))}
          </select>

          <input
            value={depForm.description}
            onChange={(e) =>
              setDepForm((p) => ({ ...p, description: e.target.value }))
            }
            placeholder="Optional dependency description"
            className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-2 text-xs text-[#202420]"
          />

          <button
            type="submit"
            disabled={depBusy}
            className="atlas-pill-lime inline-flex items-center justify-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold"
          >
            <GitBranch className="h-3.5 w-3.5" aria-hidden="true" />
            {depBusy ? 'Linking...' : 'Create DEPENDS_ON'}
          </button>
        </form>
      )}

      {error && (
        <div className="flex items-start gap-2.5 rounded-2xl border border-[#E76F51]/50 bg-[#E76F51]/12 p-4 text-xs font-medium text-[#8C2D15]">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E76F51]" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      <GraphLegend />

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="atlas-card-tactile relative h-[600px] overflow-hidden bg-[#FFFFFF] xl:col-span-9">
          {loading ? (
            <div className="flex h-full items-center justify-center text-sm font-medium text-[#5C635C]">
              Loading graph from Neo4j...
            </div>
          ) : filteredGraph.nodes.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center p-8 text-center">
              <Share2 className="h-10 w-10 text-[#625BF6]/50" aria-hidden="true" />
              <p className="mt-3 font-heading text-sm font-bold text-[#202420]">
                No graph nodes to visualize
              </p>
              <p className="mt-1 max-w-md text-xs text-[#5C635C]">
                Add memories or seed synthetic demonstration records into Neo4j to
                explore entities, sources, contexts, and relationships.
              </p>
            </div>
          ) : (
            <ReactFlow
              nodes={nodes}
              edges={edges}
              onNodesChange={onNodesChange}
              onEdgesChange={onEdgesChange}
              onNodeClick={(_, node) => setSelectedNode(node.data?.rawNode || null)}
              fitView
            >
              <Background color="rgba(32, 36, 32, 0.16)" gap={20} />
              <Controls />
              <MiniMap
                nodeColor={(n) => {
                  const raw = n.data?.rawNode;
                  return raw ? getNodeVisualStyle(raw).border : '#5C635C';
                }}
                maskColor="rgba(247, 247, 242, 0.72)"
                style={{ backgroundColor: '#EFEFE8', border: '1px solid #202420' }}
              />
            </ReactFlow>
          )}
        </div>

        <aside className="flex flex-col gap-4 xl:col-span-3">
          {(rawGraph.nodes || []).length > 200 && (
            <div className="rounded-xl border border-[#E76F51]/45 bg-[#E76F51]/12 px-3.5 py-2.5 text-xs text-[#8C2D15]">
              Graph capped at 200 nodes for smooth rendering. Filter by Entity Scope to inspect denser neighborhoods.
            </div>
          )}

          <section className="atlas-card flex-1 p-4">
            <div className="flex items-center justify-between border-b border-[#202420]/10 pb-2.5">
              <h2 className="font-heading text-sm font-bold text-[#202420]">Node Inspector</h2>
              {selectedNode && (
                <button
                  type="button"
                  onClick={() => setSelectedNode(null)}
                  className="rounded p-0.5 text-[#5C635C] hover:bg-[#EFEFE8] hover:text-[#202420]"
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </button>
              )}
            </div>

            {!selectedNode ? (
              <p className="mt-4 text-xs text-[#5C635C]">
                Click any node in the Neural Atlas graph canvas to inspect its Neo4j metadata and
                properties.
              </p>
            ) : (
              <div className="mt-3 space-y-3 text-xs">
                <div>
                  <span className="rounded-md border border-[#202420] bg-[#D5F24B] px-2 py-0.5 font-mono text-[11px] font-bold text-[#202420]">
                    {selectedNode.node_type}
                  </span>
                  <h3 className="mt-1.5 font-heading text-sm font-bold text-[#202420]">
                    {selectedNode.label}
                  </h3>
                </div>

                <dl className="max-h-[430px] space-y-2 overflow-y-auto pr-1">
                  {Object.entries(selectedNode.properties || {}).map(([k, v]) => (
                    <div
                      key={k}
                      className="rounded-xl border border-[#202420]/10 bg-[#F7F7F2] p-2.5"
                    >
                      <dt className="font-mono text-[10px] font-semibold uppercase text-[#5C635C]">
                        {k}
                      </dt>
                      <dd className="mt-0.5 break-words font-mono text-[11px] text-[#202420]">
                        {typeof v === 'object' && v !== null
                          ? JSON.stringify(v)
                          : String(v ?? 'null')}
                      </dd>
                    </div>
                  ))}
                </dl>
              </div>
            )}
          </section>
        </aside>
      </div>
    </div>
  );
}
