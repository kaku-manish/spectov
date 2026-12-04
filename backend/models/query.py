"""Phase 5 query understanding, intent classification, and retrieval request schemas."""

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class QueryIntent(str, Enum):
    """Supported Phase 5 retrieval intents."""

    CURRENT_FACT = "current_fact"
    HISTORICAL_FACT = "historical_fact"
    TEMPORAL_RANGE = "temporal_range"
    MEMORY_HISTORY = "memory_history"
    CONTEXT_SPECIFIC = "context_specific"
    CONFLICT_INSPECTION = "conflict_inspection"
    SOURCE_PROVENANCE = "source_provenance"
    CONFIDENCE_EXPLANATION = "confidence_explanation"
    DECISION_EXPLANATION = "decision_explanation"
    DEPENDENCY_IMPACT = "dependency_impact"
    ENTITY_SUMMARY = "entity_summary"
    COMPARISON = "comparison"
    GENERAL_MEMORY_SEARCH = "general_memory_search"
    UNKNOWN_INTENT = "unknown_intent"


class TemporalScope(BaseModel):
    """Parsed temporal scope for a natural-language memory retrieval query."""

    type: Literal[
        "current",
        "historical_point",
        "temporal_range",
        "history",
        "future",
        "unspecified",
    ] = "current"
    as_of: str | None = None
    range_start: str | None = None
    range_end: str | None = None
    temporal_expression: str | None = None
    temporal_precision: str = "none"
    resolved_from_conversation: bool = False


class StructuredQuery(BaseModel):
    """Canonical structured retrieval specification derived from a user question."""

    original_question: str
    query_intent: QueryIntent = QueryIntent.GENERAL_MEMORY_SEARCH
    entities: list[str] = Field(default_factory=list)
    resolved_entity_ids: list[str] = Field(default_factory=list)
    ambiguous_entities: list[str] = Field(default_factory=list)
    properties: list[str] = Field(default_factory=list)
    value_hints: list[str] = Field(default_factory=list)
    context: dict[str, Any] = Field(default_factory=dict)
    temporal_scope: TemporalScope = Field(default_factory=TemporalScope)
    include_historical: bool = False
    include_disputed: bool = False
    include_scheduled: bool = False
    include_decisions: bool = False
    include_sources: bool = True
    requires_clarification: bool = False
    clarification_reason: str | None = None
    missing_fields: list[str] = Field(default_factory=list)
    used_gemini_parser: bool = False
    parsed_from_conversation: bool = False


class QueryRequest(BaseModel):
    """Request payload for POST /api/query and POST /api/query/retrieve."""

    question: str = Field(..., min_length=1, max_length=2000)
    conversation_id: str | None = Field(default=None, max_length=120)
    as_of_date: str | None = Field(default=None, max_length=64)
    context_override: dict[str, Any] | None = None
    top_k: int | None = Field(default=None, ge=1, le=50)
    include_sources: bool = True
    include_retrieval_trace: bool = True
    reference_now: str | None = Field(default=None, max_length=64)

    @field_validator("question", mode="before")
    @classmethod
    def clean_question(cls, val: object) -> str:
        text = str(val or "").strip()
        if not text:
            raise ValueError("question must not be empty.")
        return text

    @field_validator("conversation_id", "as_of_date", "reference_now", mode="before")
    @classmethod
    def clean_optional_str(cls, val: object) -> str | None:
        if val is None:
            return None
        text = str(val).strip()
        return text if text else None
