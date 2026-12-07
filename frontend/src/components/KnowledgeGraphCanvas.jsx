import { useEffect, useMemo } from 'react';
import {
  Background,
  Controls,
  MarkerType,
  ReactFlow,
  useEdgesState,
  useNodesState,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import GraphLegend from './common/GraphLegend';
import { formatPropertyLabel, getMemoryStatusTheme } from '../utils/formatters';

function formatReadableNodeLabel(node) {
  const props = node.properties || {};
  if (node.node_type === 'Memory') {
    const propLabel = props.property ? formatPropertyLabel(props.property) : '';
    const val = props.value !== undefined && props.value !== null ? String(props.value) : '';
    if (propLabel && val) {
      return `${propLabel}: ${val}`;
    }
  }
  if (node.node_type === 'MemoryDecision') {
    const op = props.selected_action || props.recommended_action || '';
    if (op) return `Decision: ${String(op).replace('DecisionOperation.', '')}`;
  }
  if (node.node_type === 'Conflict') {
    return String(node.label || 'Conflict').replace(/_/g, ' ');
  }
  return String(node.label || node.id).replace('DecisionOperation.', '');
}

export function getGraphNodeVisualStyle(apiNode) {
  if (apiNode.node_type === 'Entity') {
    return {
      bg: '#1C201C',
      border: '#1C201C',
      tagBg: '#D5F24B',
      tagText: '#1C201C',
      titleColor: '#F8F8F5',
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
      titleColor: '#1C201C',
      tag: theme.label,
    };
  }
  if (apiNode.node_type === 'Context') {
    return {
      bg: '#EEF2FF',
      border: '#625BF6',
      tagBg: '#625BF6',
      tagText: '#FFFFFF',
      titleColor: '#1C201C',
      tag: 'Context',
    };
  }
  if (apiNode.node_type === 'Source') {
    return {
      bg: '#FFFFFF',
      border: '#64748B',
      tagBg: '#F1F5F9',
      tagText: '#334155',
      titleColor: '#1C201C',
      tag: 'Source',
    };
  }
  if (apiNode.node_type === 'Conflict') {
    return {
      bg: '#FFF7ED',
      border: '#E76F51',
      tagBg: '#E76F51',
      tagText: '#FFFFFF',
      titleColor: '#9A3412',
      tag: 'Conflict',
    };
  }
  if (apiNode.node_type === 'MemoryDecision') {
    return {
      bg: '#F5F3FF',
      border: '#625BF6',
      tagBg: '#625BF6',
      tagText: '#FFFFFF',
      titleColor: '#1C201C',
      tag: 'Decision',
    };
  }
  return {
    bg: '#FFFFFF',
    border: '#64748B',
    tagBg: '#F1F5F9',
    tagText: '#1C201C',
    titleColor: '#1C201C',
    tag: apiNode.node_type,
  };
}

function getEdgeStyle(relType) {
  switch (relType) {
    case 'SUPERSEDES':
      return { stroke: '#625BF6', strokeWidth: 2, animated: true };
    case 'CONTRADICTS':
    case 'INVOLVES':
      return { stroke: '#E76F51', strokeWidth: 2, strokeDasharray: '5 4' };
    case 'DEPENDS_ON':
      return { stroke: '#4338CA', strokeWidth: 2 };
    case 'VALID_IN':
      return { stroke: '#625BF6', strokeWidth: 1.5 };
    case 'DERIVED_FROM':
      return { stroke: '#64748B', strokeWidth: 1.4 };
    case 'SUPPORTS':
      return { stroke: '#15803D', strokeWidth: 1.8 };
    case 'EVALUATED':
    case 'BASED_ON':
      return { stroke: '#625BF6', strokeWidth: 1.4, strokeDasharray: '4 3' };
    case 'RESULTED_IN':
    case 'RESOLVED':
      return { stroke: '#15803D', strokeWidth: 2 };
    default:
      return { stroke: '#64748B', strokeWidth: 1.4 };
  }
}

function formatEdgeLabel(relType) {
  switch (relType) {
    case 'HAS_MEMORY':
      return 'has memory';
    case 'SUPERSEDES':
      return 'supersedes';
    case 'CONTRADICTS':
      return 'contradicts';
    case 'DEPENDS_ON':
      return 'depends on';
    case 'VALID_IN':
      return 'context';
    case 'DERIVED_FROM':
      return 'source';
    case 'SUPPORTS':
      return 'supports';
    case 'INVOLVES':
      return 'involves';
    case 'RESULTED_IN':
      return 'created';
    case 'BASED_ON':
      return 'evaluated';
    default:
      return String(relType || '').toLowerCase().replace(/_/g, ' ');
  }
}

function buildLaidOutNodes(rawNodes) {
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

    const visual = getGraphNodeVisualStyle(n);
    const displayLabel = formatReadableNodeLabel(n);
    const x = 40 + col * 290;
    const y = 40 + rowIdx * 135;

    return {
      id: n.id,
      position: { x, y },
      data: {
        label: (
          <div className="space-y-1 text-left">
            <span
              className="inline-block rounded px-1.5 py-0.5 text-[10px] font-semibold"
              style={{ backgroundColor: visual.tagBg, color: visual.tagText }}
            >
              {visual.tag}
            </span>
            <div
              className="truncate font-heading text-xs font-semibold"
              style={{ color: visual.titleColor }}
              title={displayLabel}
            >
              {displayLabel}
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
        width: 225,
        boxShadow: '0 2px 6px rgba(28, 32, 28, 0.06)',
      },
    };
  });
}

export default function KnowledgeGraphCanvas({
  graph,
  heightClass = 'h-[460px]',
  onSelectNode = null,
  emptyMessage = 'No graph relationships to display yet.',
  resetKey = 'default',
  showLegend = true,
}) {
  const rawNodes = useMemo(() => (graph?.nodes || []).slice(0, 200), [graph?.nodes]);
  const rawEdges = useMemo(() => {
    const ids = new Set(rawNodes.map((n) => n.id));
    return (graph?.edges || [])
      .filter((e) => ids.has(e.source) && ids.has(e.target))
      .slice(0, 300);
  }, [graph?.edges, rawNodes]);

  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);

  useEffect(() => {
    const laidOutNodes = buildLaidOutNodes(rawNodes);
    const rfEdges = rawEdges.map((e) => {
      const style = getEdgeStyle(e.relationship_type);
      return {
        id: e.id,
        source: e.source,
        target: e.target,
        label: formatEdgeLabel(e.relationship_type || e.label),
        animated: Boolean(style.animated),
        style: {
          stroke: style.stroke,
          strokeWidth: style.strokeWidth,
          strokeDasharray: style.strokeDasharray,
        },
        labelStyle: {
          fill: '#1C201C',
          fontSize: 10,
          fontWeight: 600,
        },
        labelBgStyle: { fill: '#FFFFFF', fillOpacity: 0.92 },
        labelBgPadding: [4, 2],
        labelBgBorderRadius: 4,
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: style.stroke,
        },
      };
    });
    setNodes(laidOutNodes);
    setEdges(rfEdges);
  }, [rawNodes, rawEdges, setNodes, setEdges]);

  return (
    <div className="space-y-3">
      {showLegend && <GraphLegend />}
      <div
        className={`relative w-full overflow-hidden rounded-xl border border-[#1C201C]/12 bg-white ${heightClass}`}
      >
        {rawNodes.length === 0 ? (
          <div className="flex h-full items-center justify-center px-6 text-center text-xs text-[#6B726B]">
            {emptyMessage}
          </div>
        ) : (
          <ReactFlow
            key={`${resetKey}-${rawNodes.length}-${rawEdges.length}`}
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onNodeClick={
              onSelectNode ? (_, node) => onSelectNode(node.data?.rawNode || null) : undefined
            }
            fitView
            fitViewOptions={{ padding: 0.2 }}
          >
            <Background color="rgba(28, 32, 28, 0.08)" gap={20} />
            <Controls showInteractive={false} />
          </ReactFlow>
        )}
      </div>
    </div>
  );
}
