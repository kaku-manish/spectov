"""Neo4j repository for knowledge graph visualization, timeline, and dashboard queries."""

from typing import Any

from backend.database import graph_queries, phase4_queries
from backend.database.neo4j_db import Neo4jDatabase
from backend.models.memory import MemoryEventResponse
from backend.models.relationship import (
    DashboardCounts,
    GraphEdgeResponse,
    GraphNodeResponse,
    GraphResponse,
)
from backend.repositories._decoders import (
    decode_event_node,
    decode_json_dict,
    decode_memory_record,
)


def _graph_node_identity(node: Any) -> tuple[str, str, str, str | None, dict[str, Any]]:
    labels = set(getattr(node, "labels", ()))
    props = dict(node)

    if "Entity" in labels:
        return (
            f"entity:{props['entity_id']}",
            props.get("canonical_name", props["entity_id"]),
            "Entity",
            None,
            {
                "entity_id": props["entity_id"],
                "canonical_name": props.get("canonical_name"),
                "normalized_name": props.get("normalized_name"),
                "entity_type": props.get("entity_type"),
                "aliases": list(props.get("aliases") or []),
                "created_at": props.get("created_at"),
            },
        )
    if "Memory" in labels:
        return (
            f"memory:{props['memory_id']}",
            f"{props.get('property', '')}: {props.get('value', '')}",
            "Memory",
            props.get("status"),
            {
                "memory_id": props["memory_id"],
                "property": props.get("property"),
                "value": props.get("value"),
                "data_type": props.get("data_type"),
                "raw_text": props.get("raw_text"),
                "status": props.get("status"),
                "version": props.get("version"),
                "valid_from": props.get("valid_from"),
                "valid_until": props.get("valid_until"),
                "recorded_at": props.get("recorded_at"),
                "confidence": props.get("confidence"),
                "tags": list(props.get("tags") or []),
                "metadata": decode_json_dict(props.get("metadata_json")),
            },
        )
    if "Source" in labels:
        return (
            f"source:{props['source_id']}",
            props.get("source_name", props["source_id"]),
            "Source",
            "verified" if props.get("verified") else "unverified",
            {
                "source_id": props["source_id"],
                "source_name": props.get("source_name"),
                "source_type": props.get("source_type"),
                "reliability_score": props.get("reliability_score"),
                "verified": bool(props.get("verified", False)),
                "description": props.get("description"),
            },
        )
    if "Context" in labels:
        return (
            f"context:{props['context_id']}",
            props.get("context_name", props["context_id"]),
            "Context",
            None,
            {
                "context_id": props["context_id"],
                "context_name": props.get("context_name"),
                "context_type": props.get("context_type"),
                "normalized_key": props.get("normalized_key"),
                "context": decode_json_dict(props.get("context_json")),
            },
        )
    if "Conflict" in labels:
        return (
            f"conflict:{props['conflict_id']}",
            f"Conflict: {props.get('conflict_type', 'contradiction')}",
            "Conflict",
            props.get("status"),
            {
                "conflict_id": props["conflict_id"],
                "conflict_type": props.get("conflict_type"),
                "status": props.get("status"),
                "description": props.get("description"),
                "existing_memory_id": props.get("existing_memory_id"),
                "incoming_memory_id": props.get("incoming_memory_id"),
                "detected_at": props.get("detected_at"),
                "resolution_action": props.get("resolution_action"),
                "decision_id": props.get("decision_id"),
            },
        )
    if "MemoryDecision" in labels:
        action = props.get("recommended_action", "FLAG")
        return (
            f"decision:{props['decision_id']}",
            f"Decision: {action}",
            "MemoryDecision",
            props.get("execution_status", "pending_review"),
            {
                "decision_id": props["decision_id"],
                "recommended_action": action,
                "selected_action": props.get("selected_action"),
                "conflict_type": props.get("conflict_type"),
                "confidence_score": props.get("confidence_score"),
                "strength_band": props.get("strength_band"),
                "execution_status": props.get("execution_status"),
                "explanation": props.get("explanation"),
                "created_at": props.get("created_at"),
                "executed_at": props.get("executed_at"),
            },
        )

    fallback_id = str(props.get("id") or id(node))
    return (fallback_id, fallback_id, "Node", None, props)


class GraphRepository:
    """Data access layer for graph visualization, timelines, and dashboard counts."""

    def __init__(self, db: Neo4jDatabase) -> None:
        self._db = db

    def get_graph(self, entity_id: str | None = None) -> GraphResponse | None:
        def _work(tx):
            query = graph_queries.GET_ENTITY_SUBGRAPH if entity_id else graph_queries.GET_FULL_GRAPH
            params = {"entity_id": entity_id} if entity_id else {}
            rec = tx.run(query, **params).single()
            if not rec:
                if entity_id:
                    return None
                return GraphResponse(
                    nodes=[],
                    edges=[],
                    total_nodes=0,
                    total_edges=0,
                    entity_filter=None,
                )

            node_map: dict[str, GraphNodeResponse] = {}
            for raw_node in rec["nodes"] or []:
                if raw_node is None:
                    continue
                node_id, label, node_type, status, props = _graph_node_identity(raw_node)
                node_map[node_id] = GraphNodeResponse(
                    id=node_id,
                    label=label,
                    node_type=node_type,
                    status=status,
                    properties=props,
                )

            edges: list[GraphEdgeResponse] = []
            seen_edges: set[str] = set()
            for item in rec["rels"] or []:
                rel = item.get("rel")
                src = item.get("src")
                dst = item.get("dst")
                if rel is None or src is None or dst is None:
                    continue
                src_id = _graph_node_identity(src)[0]
                dst_id = _graph_node_identity(dst)[0]
                rel_type = getattr(rel, "type", str(rel))
                edge_id = f"{src_id}-[{rel_type}]->{dst_id}"
                if edge_id in seen_edges:
                    continue
                seen_edges.add(edge_id)
                edges.append(
                    GraphEdgeResponse(
                        id=edge_id,
                        source=src_id,
                        target=dst_id,
                        label=rel_type,
                        relationship_type=rel_type,
                        properties=dict(rel),
                    )
                )

            nodes = list(node_map.values())
            return GraphResponse(
                nodes=nodes,
                edges=edges,
                total_nodes=len(nodes),
                total_edges=len(edges),
                entity_filter=entity_id,
            )

        return self._db.execute_read(_work)

    def get_entity_timeline(self, entity_id: str) -> list[dict[str, Any]]:
        def _work(tx):
            rows = tx.run(graph_queries.GET_ENTITY_TIMELINE, entity_id=entity_id)
            entries: list[dict[str, Any]] = []
            for r in rows:
                entries.append(
                    {
                        "memory": decode_memory_record(r["m"], r["e"], r["s"], r["c"]),
                        "supersedes_memory_id": r["supersedes_memory_id"],
                        "superseded_by_memory_id": r["superseded_by_memory_id"],
                    }
                )
            return entries

        return self._db.execute_read(_work)

    def get_dashboard_counts(self) -> DashboardCounts:
        def _work(tx):
            rec = tx.run(graph_queries.GET_DASHBOARD_COUNTS).single()
            if not rec:
                return DashboardCounts()
            dec_rec = tx.run(phase4_queries.GET_DECISION_DASHBOARD_STATS).single()
            return DashboardCounts(
                total_memories=int(rec["total_memories"] or 0),
                current_memories=int(rec["current_memories"] or 0),
                historical_memories=int(rec["historical_memories"] or 0),
                disputed_memories=int(rec["disputed_memories"] or 0),
                pending_review_memories=int(rec["pending_review_memories"] or 0),
                scheduled_memories=int(rec["scheduled_memories"] or 0),
                rejected_memories=int(rec["rejected_memories"] or 0),
                archived_memories=int(rec["archived_memories"] or 0),
                total_entities=int(rec["total_entities"] or 0),
                total_sources=int(rec["total_sources"] or 0),
                open_conflicts=int(rec["open_conflicts"] or 0),
                resolved_conflicts=int(dec_rec["resolved_conflicts"] or 0) if dec_rec else 0,
                total_conflicts=int(rec["total_conflicts"] or 0),
                total_decisions=int(dec_rec["total_decisions"] or 0) if dec_rec else 0,
                pending_vector_sync=int(dec_rec["pending_vector_sync"] or 0) if dec_rec else 0,
                total_graph_relationships=int(rec["total_graph_relationships"] or 0),
            )

        return self._db.execute_read(_work)

    def get_decision_metrics(self) -> dict[str, Any]:
        def _work(tx):
            rec = tx.run(phase4_queries.GET_DECISION_DASHBOARD_STATS).single()
            if not rec:
                return {"decisions_by_operation": {}, "avg_reasoning_latency_ms": 0.0}
            counts: dict[str, int] = {}
            for action in rec["actions"] or []:
                if action:
                    counts[action] = counts.get(action, 0) + 1
            return {
                "decisions_by_operation": counts,
                "avg_reasoning_latency_ms": round(float(rec["avg_latency"] or 0.0), 2),
            }

        return self._db.execute_read(_work)

    def get_recent_events(self, limit: int = 15) -> list[MemoryEventResponse]:
        def _work(tx):
            rows = tx.run(graph_queries.GET_RECENT_EVENTS, limit=limit)
            return [decode_event_node(r["ev"]) for r in rows]

        return self._db.execute_read(_work)
