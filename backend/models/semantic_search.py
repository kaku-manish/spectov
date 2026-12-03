"""Pydantic schemas for ChromaDB semantic search and related-memory candidate detection."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from backend.models.memory import MemoryRecordResponse


class MatchClassification(str, Enum):
    """Preliminary Phase 3 relationship candidate labels (not final Phase 4 decisions)."""

    EXACT_MATCH_CANDIDATE = "exact_match_candidate"
    SEMANTIC_DUPLICATE_CANDIDATE = "semantic_duplicate_candidate"
    RELATED_CANDIDATE = "related_candidate"
    DIFFERING_VALUE_CANDIDATE = "differing_value_candidate"
    DIFFERENT_CONTEXT_CANDIDATE = "different_context_candidate"
    AMBIGUOUS_ENTITY_CANDIDATE = "ambiguous_entity_candidate"
    NO_RELATED_MEMORY_FOUND = "no_related_memory_found"


class RelatedMemoryCandidate(BaseModel):
    """Comparison between an incoming structured fact and an existing Neo4j memory."""

    existing_memory_id: str
    existing_entity_id: str
    existing_entity: str
    existing_property: str
    existing_value: str
    existing_context: dict[str, Any] = Field(default_factory=dict)
    existing_valid_from: str | None = None
    existing_valid_until: str | None = None
    existing_source_id: str
    existing_source_name: str | None = None
    existing_source_verified: bool | None = None
    existing_status: str
    existing_raw_text: str
    same_entity: bool
    same_property: bool
    context_match: bool
    value_match: bool
    matching_fields: list[str] = Field(default_factory=list)
    differing_fields: list[str] = Field(default_factory=list)
    semantic_similarity: float
    similarity_band: str
    classification: MatchClassification
    note: str = "Requires Phase 4 reasoning"


class SemanticSearchRequest(BaseModel):
    """Payload for POST /api/search/semantic."""

    query: str = Field(..., min_length=1, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=50)
    entity_id: str | None = None
    property: str | None = None
    context: dict[str, Any] | None = None
    status: str | None = None
    include_archived: bool = False
    include_rejected: bool = False


class SemanticSearchHit(BaseModel):
    """Single semantic search result backed by authoritative Neo4j memory record."""

    memory: MemoryRecordResponse
    semantic_similarity: float
    cosine_distance: float | None = None
    similarity_band: str
    metadata_boost: float = 0.0
    combined_score: float
    matched_on: list[str] = Field(default_factory=list)


class SemanticSearchResponse(BaseModel):
    """Response for POST /api/search/semantic."""

    query: str
    model_name: str
    embedding_dimension: int
    top_k: int
    results: list[SemanticSearchHit] = Field(default_factory=list)
    processing_time_ms: float


class RelatedSearchRequest(BaseModel):
    """Payload for POST /api/search/related."""

    entity: str | None = None
    entity_id: str | None = None
    property: str | None = None
    value: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)
    raw_text: str = Field(..., min_length=1, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=50)


class RelatedSearchResponse(BaseModel):
    """Response for POST /api/search/related."""

    candidates: list[RelatedMemoryCandidate] = Field(default_factory=list)
    model_name: str
    top_k: int
    processing_time_ms: float
