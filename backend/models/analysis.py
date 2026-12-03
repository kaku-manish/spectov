"""Pydantic schemas for read-only AI memory analysis previews, entity resolution, and confirmation."""

from typing import Any

from pydantic import BaseModel, Field, field_validator

from backend.models.decision import MemoryDecisionResponse
from backend.models.extraction import ExtractedFact, ExtractedRelationship
from backend.models.memory import MemoryRecordResponse, MemoryStatus
from backend.models.reasoning import DependencyImpactItem
from backend.models.semantic_search import RelatedMemoryCandidate


class EntityMatchCandidate(BaseModel):
    """Candidate existing entity matched during entity resolution."""

    entity_id: str
    canonical_name: str
    normalized_name: str
    entity_type: str
    match_type: str
    similarity: float | None = None


class EntityResolutionResult(BaseModel):
    """Outcome of resolving an extracted or supplied entity name against Neo4j."""

    input_entity: str
    canonical_entity: str | None = None
    entity_id: str | None = None
    match_type: str
    requires_review: bool
    candidates: list[EntityMatchCandidate] = Field(default_factory=list)


class EntityResolveRequest(BaseModel):
    """Payload for POST /api/entities/resolve."""

    entity_name: str = Field(..., min_length=1, max_length=200)
    entity_type: str | None = None
    use_semantic: bool = True


class AnalyzeMemoryRequest(BaseModel):
    """Payload for POST /api/memory/analyze."""

    text: str = Field(..., min_length=1, max_length=8000)
    source_id: str = Field(..., min_length=1, max_length=120)
    context: dict[str, Any] | None = None
    effective_date: str | None = None
    timezone: str | None = None

    @field_validator("text", "source_id", mode="before")
    @classmethod
    def strip_required(cls, val: object) -> str:
        text = str(val or "").strip()
        if not text:
            raise ValueError("Field must not be empty.")
        return text


class AnalyzedFactItem(BaseModel):
    """Per-fact analysis bundle combining extracted fact, entity resolution, related memories, and Phase 4 decision."""

    fact: ExtractedFact
    entity_resolution: EntityResolutionResult | None = None
    related_memories: list[RelatedMemoryCandidate] = Field(default_factory=list)
    decision: MemoryDecisionResponse | None = None


class AnalysisPreviewResponse(BaseModel):
    """Read-only AI extraction, semantic matching, and Phase 4 decision preview returned prior to user confirmation."""

    analysis_id: str
    status: str = "review_required"
    source_id: str
    source_name: str | None = None
    source_verified: bool | None = None
    input_text: str
    created_at: str
    expires_at: str
    extracted_facts: list[ExtractedFact] = Field(default_factory=list)
    extracted_relationships: list[ExtractedRelationship] = Field(default_factory=list)
    entity_candidates: list[EntityResolutionResult] = Field(default_factory=list)
    related_memories: list[RelatedMemoryCandidate] = Field(default_factory=list)
    fact_analyses: list[AnalyzedFactItem] = Field(default_factory=list)
    decisions: list[MemoryDecisionResponse] = Field(default_factory=list)
    affected_entities: list[DependencyImpactItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    processing_time_ms: float


class ConfirmedFactInput(BaseModel):
    """User-reviewed & confirmed fact payload submitted to POST /api/memory/confirm."""

    fact_id: str | None = None
    entity_id: str | None = None
    entity: str = Field(..., min_length=1, max_length=200)
    entity_type: str = Field(default="concept", min_length=1, max_length=80)
    property: str = Field(..., min_length=1, max_length=120)
    value: str | int | float | bool
    data_type: str = Field(default="string", min_length=1, max_length=40)
    previous_value: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)
    event_time: str | None = None
    valid_from: str | None = None
    valid_until: str | None = None
    temporal_expression: str | None = None
    temporal_precision: str | None = None
    assertion_type: str = "affirmed"
    raw_text: str = Field(..., min_length=1, max_length=2000)
    status: MemoryStatus = MemoryStatus.PENDING_REVIEW
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    register_alias: str | None = None
    # Phase 4 optional decision confirmation controls
    decision_id: str | None = None
    selected_action: str | None = None
    target_memory_id: str | None = None
    apply_decision: bool = False
    confirm_replace: bool = False
    decision_reason: str | None = None
    actor: str | None = None

    @field_validator("status")
    @classmethod
    def restrict_ai_confirm_status(cls, value: MemoryStatus) -> MemoryStatus:
        """Prevent AI-confirmed incoming facts from bypassing human/Phase 4 review as 'current'."""
        allowed = {
            MemoryStatus.PENDING_REVIEW,
            MemoryStatus.SCHEDULED,
            MemoryStatus.DISPUTED,
        }
        if value not in allowed:
            raise ValueError(
                f"AI-extracted confirmations may only use status pending_review, scheduled, or disputed (received '{value.value}')."
            )
        return value


class ConfirmedRelationshipInput(BaseModel):
    """User-confirmed entity dependency or support link."""

    source_entity: str = Field(..., min_length=1, max_length=200)
    relationship_type: str = Field(default="DEPENDS_ON", min_length=1)
    target_entity: str = Field(..., min_length=1, max_length=200)


class ConfirmAnalysisRequest(BaseModel):
    """Payload for POST /api/memory/confirm."""

    analysis_id: str = Field(..., min_length=1)
    idempotency_key: str = Field(..., min_length=1, max_length=120)
    source_id: str = Field(..., min_length=1)
    facts: list[ConfirmedFactInput] = Field(default_factory=list)
    relationships: list[ConfirmedRelationshipInput] = Field(default_factory=list)


class ConfirmAnalysisResponse(BaseModel):
    """Persistence summary returned by POST /api/memory/confirm."""

    analysis_id: str
    idempotency_key: str
    stored_memories: list[MemoryRecordResponse] = Field(default_factory=list)
    stored_relationships: list[dict[str, Any]] = Field(default_factory=list)
    indexing_results: list[dict[str, Any]] = Field(default_factory=list)
    applied_decisions: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
