"""Shared Neo4j node/record decoding helpers."""

import json
from typing import Any

from backend.models.conflict import ConflictResponse, ConflictStatus
from backend.models.decision import MemoryDecisionResponse
from backend.models.entity import EntityResponse
from backend.models.memory import (
    MemoryEventResponse,
    MemoryRecordResponse,
    MemoryStatus,
)
from backend.models.source import SourceResponse


def decode_json_dict(raw_value: Any) -> dict[str, Any]:
    """Decode serialized JSON string properties stored on Neo4j nodes."""
    if raw_value is None:
        return {}
    if isinstance(raw_value, dict):
        return raw_value
    if isinstance(raw_value, str) and raw_value.strip():
        try:
            parsed = json.loads(raw_value)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def decode_optional_json_dict(raw_value: Any) -> dict[str, Any] | None:
    """Decode optional serialized JSON string into a dict or None."""
    if raw_value is None:
        return None
    if isinstance(raw_value, dict):
        return raw_value
    if isinstance(raw_value, str) and raw_value.strip():
        try:
            parsed = json.loads(raw_value)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None
    return None


def _node_props(node: Any) -> dict[str, Any]:
    return dict(node) if node is not None else {}


def decode_entity_node(node: Any, memory_count: int = 0) -> EntityResponse:
    """Convert a Neo4j Entity node into an EntityResponse."""
    props = _node_props(node)
    return EntityResponse(
        entity_id=props["entity_id"],
        canonical_name=props["canonical_name"],
        normalized_name=props["normalized_name"],
        entity_type=props.get("entity_type", "concept"),
        aliases=list(props.get("aliases") or []),
        description=props.get("description"),
        created_at=props["created_at"],
        memory_count=int(memory_count or 0),
    )


def decode_source_node(node: Any, memory_count: int = 0) -> SourceResponse:
    """Convert a Neo4j Source node into a SourceResponse."""
    props = _node_props(node)
    return SourceResponse(
        source_id=props["source_id"],
        source_name=props["source_name"],
        source_type=props["source_type"],
        reliability_score=props.get("reliability_score"),
        verified=bool(props.get("verified", False)),
        description=props.get("description"),
        created_at=props["created_at"],
        memory_count=int(memory_count or 0),
    )


def decode_memory_record(
    memory_node: Any,
    entity_node: Any,
    source_node: Any,
    context_node: Any,
) -> MemoryRecordResponse:
    """Convert joined Neo4j Memory, Entity, Source, and Context nodes into MemoryRecordResponse."""
    m = _node_props(memory_node)
    e = _node_props(entity_node)
    s = _node_props(source_node)
    c = _node_props(context_node)

    return MemoryRecordResponse(
        memory_id=m["memory_id"],
        entity_id=e["entity_id"],
        entity=e["canonical_name"],
        property=m["property"],
        value=m["value"],
        data_type=m.get("data_type", "string"),
        context=decode_json_dict(c.get("context_json")),
        context_id=c.get("context_id"),
        raw_text=m["raw_text"],
        source_id=s["source_id"],
        source_name=s.get("source_name"),
        source_type=s.get("source_type"),
        source_verified=s.get("verified"),
        source_reliability=s.get("reliability_score"),
        confidence=m.get("confidence"),
        valid_from=m.get("valid_from"),
        valid_until=m.get("valid_until"),
        event_time=m.get("event_time"),
        temporal_expression=m.get("temporal_expression"),
        temporal_precision=m.get("temporal_precision"),
        assertion_type=m.get("assertion_type"),
        previous_value=m.get("previous_value"),
        recorded_at=m["recorded_at"],
        updated_at=m.get("updated_at"),
        status=MemoryStatus(m["status"]),
        version=int(m.get("version", 1)),
        tags=list(m.get("tags") or []),
        metadata=decode_json_dict(m.get("metadata_json")),
        vector_status=m.get("vector_status", "pending_index"),
        embedding_model=m.get("embedding_model"),
        analysis_id=m.get("analysis_id"),
    )


def decode_event_node(node: Any) -> MemoryEventResponse:
    """Convert a Neo4j MemoryEvent node into a MemoryEventResponse."""
    props = _node_props(node)
    return MemoryEventResponse(
        event_id=props["event_id"],
        action=props["action"],
        memory_id=props["memory_id"],
        timestamp=props["timestamp"],
        reason=props.get("reason", ""),
        previous_status=props.get("previous_status"),
        new_status=props.get("new_status"),
        previous_state=decode_optional_json_dict(props.get("previous_state_json")),
        new_state=decode_optional_json_dict(props.get("new_state_json")),
    )


def decode_conflict_node(
    node: Any,
    existing_memory: MemoryRecordResponse | None = None,
    incoming_memory: MemoryRecordResponse | None = None,
) -> ConflictResponse:
    """Convert a Neo4j Conflict node into a ConflictResponse."""
    props = _node_props(node)
    return ConflictResponse(
        conflict_id=props["conflict_id"],
        existing_memory_id=props["existing_memory_id"],
        incoming_memory_id=props["incoming_memory_id"],
        conflict_type=props.get("conflict_type", "contradiction"),
        status=ConflictStatus(props["status"]),
        description=props.get("description", ""),
        detected_at=props["detected_at"],
        resolved_at=props.get("resolved_at"),
        resolution=props.get("resolution"),
        registration_mode=props.get("registration_mode", "manual"),
        decision_id=props.get("decision_id"),
        recommended_action=props.get("recommended_action"),
        recommended_resolution=props.get("recommended_resolution"),
        resolution_action=props.get("resolution_action"),
        actor=props.get("actor"),
        existing_memory=existing_memory,
        incoming_memory=incoming_memory,
    )


def decode_decision_node(node: Any) -> MemoryDecisionResponse:
    """Convert a Neo4j MemoryDecision node into a validated MemoryDecisionResponse."""
    props = _node_props(node)
    payload_raw = props.get("decision_payload_json")
    if payload_raw:
        try:
            payload = json.loads(payload_raw) if isinstance(payload_raw, str) else dict(payload_raw)
            if props.get("selected_action"):
                payload["selected_action"] = props["selected_action"]
            if props.get("execution_status"):
                payload["execution_status"] = props["execution_status"]
            if props.get("executed_at") is not None:
                payload["executed_at"] = props["executed_at"]
            if props.get("actor") is not None:
                payload["actor"] = props["actor"]
            if props.get("resulting_memory_ids") is not None:
                payload["resulting_memory_ids"] = list(props["resulting_memory_ids"] or [])
            if props.get("created_conflict_ids") is not None:
                payload["created_conflict_ids"] = list(props["created_conflict_ids"] or [])
            return MemoryDecisionResponse(**payload)
        except Exception:
            pass
    raise ValueError(
        f"MemoryDecision node '{props.get('decision_id')}' missing valid decision_payload_json."
    )
