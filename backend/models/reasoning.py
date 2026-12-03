"""Phase 4 reasoning schemas for contradiction, duplicate, temporal, context, provenance, and dependency engines."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class ConflictClassification(str, Enum):
    """Supported Phase 4 conflict and relationship classifications."""

    DIRECT_CONTRADICTION = "DIRECT_CONTRADICTION"
    TEMPORAL_UPDATE = "TEMPORAL_UPDATE"
    TEMPORAL_OVERLAP = "TEMPORAL_OVERLAP"
    SEMANTIC_DUPLICATE = "SEMANTIC_DUPLICATE"
    CONTEXT_DIFFERENCE = "CONTEXT_DIFFERENCE"
    SOURCE_DISAGREEMENT = "SOURCE_DISAGREEMENT"
    NEGATION_CONFLICT = "NEGATION_CONFLICT"
    PARTIAL_INFORMATION = "PARTIAL_INFORMATION"
    AMBIGUOUS_ENTITY = "AMBIGUOUS_ENTITY"
    AMBIGUOUS_CONTEXT = "AMBIGUOUS_CONTEXT"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    NO_CONFLICT = "NO_CONFLICT"


class ContextCompatibility(str, Enum):
    """Context comparison states returned by ContextReasoningEngine."""

    EXACT_MATCH = "EXACT_MATCH"
    COMPATIBLE_CONTEXT = "COMPATIBLE_CONTEXT"
    DIFFERENT_CONTEXT = "DIFFERENT_CONTEXT"
    PARTIAL_CONTEXT = "PARTIAL_CONTEXT"
    UNKNOWN_CONTEXT = "UNKNOWN_CONTEXT"
    AMBIGUOUS_CONTEXT = "AMBIGUOUS_CONTEXT"


class ContextReasoningResult(BaseModel):
    """Structured context comparison output."""

    compatibility: ContextCompatibility
    incoming_context: dict[str, Any] = Field(default_factory=dict)
    existing_context: dict[str, Any] = Field(default_factory=dict)
    shared_dimensions: list[str] = Field(default_factory=list)
    differing_dimensions: list[str] = Field(default_factory=list)
    missing_dimensions: list[str] = Field(default_factory=list)
    can_coexist: bool = False
    is_exact_match: bool = False
    explanation: str


class TemporalRelation(str, Enum):
    """Temporal comparison outcome between incoming memory and existing record."""

    NO_EXISTING_RECORD = "NO_EXISTING_RECORD"
    EXPLICIT_MIGRATION = "EXPLICIT_MIGRATION"
    TEMPORAL_PROGRESSION = "TEMPORAL_PROGRESSION"
    HISTORICAL_BACKFILL = "HISTORICAL_BACKFILL"
    FUTURE_SCHEDULED = "FUTURE_SCHEDULED"
    FACTUAL_CORRECTION = "FACTUAL_CORRECTION"
    OVERLAPPING_VALIDITY = "OVERLAPPING_VALIDITY"
    CONCURRENT_STATE = "CONCURRENT_STATE"
    AMBIGUOUS_TEMPORAL = "AMBIGUOUS_TEMPORAL"


class TemporalReasoningResult(BaseModel):
    """Output of TemporalReasoningEngine evaluation against existing candidate intervals."""

    relation: TemporalRelation
    incoming_valid_from: str | None = None
    incoming_valid_until: str | None = None
    existing_valid_from: str | None = None
    existing_valid_until: str | None = None
    temporal_precision: str = "none"
    is_future_scheduled: bool = False
    is_historical_backfill: bool = False
    has_ambiguous_date: bool = False
    intervals_overlap: bool = False
    proposed_close_valid_until: str | None = None
    proposed_new_status: str = "pending_review"
    reason_codes: list[str] = Field(default_factory=list)
    explanation: str


class DuplicateAssessment(BaseModel):
    """Output of DuplicateDetectionEngine."""

    is_duplicate: bool = False
    duplicate_kind: str = "none"  # none | exact | semantic
    matched_memory_id: str | None = None
    same_source_repeat: bool = False
    independent_source: bool = False
    temporal_compatible: bool = False
    assertion_compatible: bool = True
    reason_codes: list[str] = Field(default_factory=list)
    explanation: str


class ContradictionAssessment(BaseModel):
    """Output of ContradictionDetectionEngine."""

    classification: ConflictClassification = ConflictClassification.NO_CONFLICT
    contradicts: bool = False
    same_entity: bool = False
    same_property: bool = False
    same_context: bool = False
    different_value: bool = False
    overlapping_validity: bool = False
    property_cardinality: str = "single_valued"
    matched_memory_id: str | None = None
    conflicting_memory_ids: list[str] = Field(default_factory=list)
    reason_codes: list[str] = Field(default_factory=list)
    explanation: str


class ProvenanceAssessment(BaseModel):
    """Evaluated source reliability & independent corroboration strength."""

    source_id: str
    source_name: str | None = None
    source_type: str | None = None
    source_verified: bool = False
    base_reliability: float = Field(..., ge=0.0, le=1.0)
    context_adjusted_authority: float = Field(..., ge=0.0, le=1.0)
    independent_supporting_sources: int = 0
    same_source_repeat_count: int = 0
    contradicting_source_count: int = 0
    existing_strongest_authority: float | None = None
    authority_margin: float | None = None
    reason_codes: list[str] = Field(default_factory=list)
    explanation: str


class DependencyImpactItem(BaseModel):
    """Potentially impacted dependent entity surfaced during dependency traversal."""

    entity_id: str
    canonical_name: str
    relationship_type: str = "DEPENDS_ON"
    depth: int = Field(..., ge=1)
    direction: str = "upstream_dependent"
    description: str | None = None
    impact_note: str


class DependencyImpactResponse(BaseModel):
    """Full dependency impact report for a memory or entity."""

    entity_id: str | None = None
    entity_name: str
    memory_id: str | None = None
    max_depth: int = 3
    potentially_affected_entities: list[DependencyImpactItem] = Field(
        default_factory=list
    )
    summary: str


class ReasoningEvaluateRequest(BaseModel):
    """Request payload for POST /api/reasoning/evaluate (read-only Phase 4 decision preview)."""

    entity: str = Field(..., min_length=1, max_length=200)
    entity_id: str | None = None
    entity_type: str = Field(default="concept", min_length=1, max_length=80)
    property: str = Field(..., min_length=1, max_length=120)
    value: str | int | float | bool
    data_type: str = Field(default="string", min_length=1, max_length=40)
    previous_value: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)
    raw_text: str | None = None
    source_id: str = Field(..., min_length=1, max_length=120)
    event_time: str | None = None
    valid_from: str | None = None
    valid_until: str | None = None
    temporal_expression: str | None = None
    temporal_precision: str = "none"
    assertion_type: str = "affirmed"
    event_type: str | None = None  # migration | correction | observation
    target_memory_id: str | None = None
    reference_now: str | None = None

    @field_validator("entity", "property", "source_id", mode="before")
    @classmethod
    def strip_required_fields(cls, val: object) -> str:
        text = str(val or "").strip()
        if not text:
            raise ValueError("Field must not be empty.")
        return text

    @field_validator("value", mode="before")
    @classmethod
    def coerce_value(cls, val: object) -> str:
        if val is None:
            raise ValueError("value must not be null.")
        if isinstance(val, bool):
            return "true" if val else "false"
        text = str(val).strip()
        if not text:
            raise ValueError("value must not be empty.")
        return text
