"""Phase 5 hybrid retrieval, eligibility filtering, ranking, context assembly, and trace schemas."""

from typing import Any

from pydantic import BaseModel, Field

from backend.models.confidence import ConfidenceBreakdown
from backend.models.query import StructuredQuery
from backend.models.reasoning import DependencyImpactItem


class RankingFactors(BaseModel):
    """Normalized [0.0, 1.0] component factors behind explainable Phase 5 memory ranking."""

    semantic_relevance: float = Field(..., ge=0.0, le=1.0)
    entity_match: float = Field(..., ge=0.0, le=1.0)
    property_match: float = Field(..., ge=0.0, le=1.0)
    context_match: float = Field(..., ge=0.0, le=1.0)
    temporal_match: float = Field(..., ge=0.0, le=1.0)
    evidence_strength: float = Field(..., ge=0.0, le=1.0)


class RetrievedMemoryItem(BaseModel):
    """Hydrated candidate memory annotated with eligibility, ranking breakdown, and provenance."""

    memory_id: str
    entity_id: str
    entity: str
    property: str
    value: str
    data_type: str = "string"
    previous_value: str | None = None
    raw_text: str
    context: dict[str, Any] = Field(default_factory=dict)
    status: str
    valid_from: str | None = None
    valid_until: str | None = None
    temporal_precision: str | None = None
    assertion_type: str | None = None
    recorded_at: str
    source_id: str
    source_name: str | None = None
    source_type: str | None = None
    source_verified: bool | None = None
    source_reliability: float | None = None
    confidence_score: float | None = None
    confidence_breakdown: ConfidenceBreakdown | None = None
    eligibility_status: str = "eligible"  # eligible | conflicting | scheduled_future | excluded
    eligibility_reason_codes: list[str] = Field(default_factory=list)
    retrieval_sources: list[str] = Field(default_factory=list)
    semantic_similarity: float = 0.0
    ranking_score: float = 0.0
    ranking_factors: RankingFactors | None = None
    related_conflict_ids: list[str] = Field(default_factory=list)
    related_decision_ids: list[str] = Field(default_factory=list)


class ExcludedCandidate(BaseModel):
    """Candidate excluded during temporal, context, or factual eligibility checks."""

    memory_id: str
    entity: str = ""
    property: str = ""
    value: str = ""
    status: str
    context: dict[str, Any] = Field(default_factory=dict)
    valid_from: str | None = None
    valid_until: str | None = None
    reason_codes: list[str] = Field(default_factory=list)
    reason: str


class RetrievalTrace(BaseModel):
    """Observable, non-secret trace of every retrieval, filtering, and ranking stage."""

    query_id: str | None = None
    query_intent: str
    entities_resolved: list[str] = Field(default_factory=list)
    entity_ids_resolved: list[str] = Field(default_factory=list)
    properties_resolved: list[str] = Field(default_factory=list)
    context: dict[str, Any] = Field(default_factory=dict)
    temporal_scope: dict[str, Any] = Field(default_factory=dict)
    graph_candidate_count: int = 0
    vector_candidate_count: int = 0
    merged_candidate_count: int = 0
    eligible_memory_count: int = 0
    historical_excluded_count: int = 0
    context_excluded_count: int = 0
    rejected_or_archived_excluded_count: int = 0
    disputed_detected_count: int = 0
    scheduled_detected_count: int = 0
    selected_memory_ids: list[str] = Field(default_factory=list)
    conflicting_memory_ids: list[str] = Field(default_factory=list)
    excluded_candidates: list[ExcludedCandidate] = Field(default_factory=list)
    evidence_source_ids: list[str] = Field(default_factory=list)
    policy_version: str = "1.0"
    ranking_weights: dict[str, float] = Field(default_factory=dict)
    retrieval_stages: list[str] = Field(default_factory=list)
    retrieval_latency_ms: float = 0.0


class AssembledEvidenceContext(BaseModel):
    """Minimal sanitized evidence bundle prepared for grounded answer generation."""

    query_id: str
    user_query: str
    query_intent: str
    selected_memories: list[dict[str, Any]] = Field(default_factory=list)
    conflicting_memories: list[dict[str, Any]] = Field(default_factory=list)
    scheduled_memories: list[dict[str, Any]] = Field(default_factory=list)
    supporting_sources: list[dict[str, Any]] = Field(default_factory=list)
    relevant_conflicts: list[dict[str, Any]] = Field(default_factory=list)
    temporal_information: list[dict[str, Any]] = Field(default_factory=list)
    dependency_paths: list[dict[str, Any]] = Field(default_factory=list)
    decision_explanations: list[dict[str, Any]] = Field(default_factory=list)
    available_contexts: list[str] = Field(default_factory=list)
    retrieval_warnings: list[str] = Field(default_factory=list)
    clarification_needed: bool = False
    clarification_prompt: str | None = None
    insufficient_evidence: bool = False
    unresolved_conflict: bool = False
    permitted_memory_ids: list[str] = Field(default_factory=list)


class RetrievalResult(BaseModel):
    """Complete output from RetrievalService for POST /api/query/retrieve and QA."""

    query_id: str
    structured_query: StructuredQuery
    selected_memories: list[RetrievedMemoryItem] = Field(default_factory=list)
    conflicting_memories: list[RetrievedMemoryItem] = Field(default_factory=list)
    scheduled_memories: list[RetrievedMemoryItem] = Field(default_factory=list)
    excluded_candidates: list[ExcludedCandidate] = Field(default_factory=list)
    dependency_paths: list[DependencyImpactItem] = Field(default_factory=list)
    relevant_conflicts: list[dict[str, Any]] = Field(default_factory=list)
    decision_explanations: list[dict[str, Any]] = Field(default_factory=list)
    evidence_context: AssembledEvidenceContext
    trace: RetrievalTrace
    retrieval_latency_ms: float = 0.0
