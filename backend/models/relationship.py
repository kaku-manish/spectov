"""Graph visualization, relationship, timeline, and dashboard schemas."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from backend.models.memory import MemoryEventResponse, MemoryRecordResponse


class RelationshipType(str, Enum):
    """Graph edge types defined in the MemoryMesh Neo4j schema."""

    HAS_MEMORY = "HAS_MEMORY"
    DERIVED_FROM = "DERIVED_FROM"
    VALID_IN = "VALID_IN"
    SUPERSEDES = "SUPERSEDES"
    CONTRADICTS = "CONTRADICTS"
    SUPPORTS = "SUPPORTS"
    DEPENDS_ON = "DEPENDS_ON"
    INVOLVES = "INVOLVES"
    HAS_EVENT = "HAS_EVENT"
    EVALUATED = "EVALUATED"
    RESULTED_IN = "RESULTED_IN"
    BASED_ON = "BASED_ON"
    RESOLVED = "RESOLVED"


class GraphNodeResponse(BaseModel):
    """Normalized graph node payload consumed by React Flow."""

    id: str
    label: str
    node_type: str
    status: str | None = None
    properties: dict[str, Any] = Field(default_factory=dict)


class GraphEdgeResponse(BaseModel):
    """Normalized graph edge payload consumed by React Flow."""

    id: str
    source: str
    target: str
    label: str
    relationship_type: str
    properties: dict[str, Any] = Field(default_factory=dict)


class GraphResponse(BaseModel):
    """Graph payload returned by GET /api/graph and GET /api/graph/{entity_id}."""

    nodes: list[GraphNodeResponse]
    edges: list[GraphEdgeResponse]
    total_nodes: int
    total_edges: int
    entity_filter: str | None = None


class TimelineEntryResponse(BaseModel):
    """Chronological timeline entry for an entity's property versions."""

    memory: MemoryRecordResponse
    supersedes_memory_id: str | None = None
    superseded_by_memory_id: str | None = None
    events: list[MemoryEventResponse] = Field(default_factory=list)


class TimelineResponse(BaseModel):
    """Timeline view payload for GET /api/timeline/{entity_id}."""

    entity_id: str
    canonical_name: str
    context_filter: str | None = None
    available_contexts: list[str] = Field(default_factory=list)
    entries: list[TimelineEntryResponse]
    total: int


class DashboardCounts(BaseModel):
    """Database-driven aggregate counts displayed on the Dashboard."""

    total_memories: int = 0
    current_memories: int = 0
    historical_memories: int = 0
    disputed_memories: int = 0
    pending_review_memories: int = 0
    scheduled_memories: int = 0
    rejected_memories: int = 0
    archived_memories: int = 0
    total_entities: int = 0
    total_sources: int = 0
    open_conflicts: int = 0
    resolved_conflicts: int = 0
    total_conflicts: int = 0
    total_decisions: int = 0
    pending_vector_sync: int = 0
    total_graph_relationships: int = 0


class DashboardResponse(BaseModel):
    """Dashboard metrics and recent activity audit feed."""

    counts: DashboardCounts
    recent_activity: list[MemoryEventResponse] = Field(default_factory=list)
    database_available: bool
    database_message: str | None = None
    vector_collection: dict[str, Any] = Field(default_factory=dict)
    indexing_summary: dict[str, Any] = Field(default_factory=dict)
    analysis_metrics: dict[str, Any] = Field(default_factory=dict)
    decision_metrics: dict[str, Any] = Field(default_factory=dict)
    query_metrics: dict[str, Any] = Field(default_factory=dict)
