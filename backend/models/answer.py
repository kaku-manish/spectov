"""Phase 5 grounded answer, citation verification, and clickable memory evidence schemas."""

from typing import Any

from pydantic import BaseModel, Field

from backend.models.confidence import ConfidenceBreakdown
from backend.models.conflict import ConflictResponse
from backend.models.decision import MemoryDecisionResponse
from backend.models.memory import MemoryEventResponse, MemoryRecordResponse
from backend.models.query import StructuredQuery
from backend.models.reasoning import DependencyImpactResponse
from backend.models.retrieval import RetrievalTrace, RetrievedMemoryItem
from backend.models.source import SourceResponse


class CitationItem(BaseModel):
    """Verified clickable citation referencing a real stored memory record."""

    memory_id: str
    entity: str
    entity_id: str
    property: str
    value: str
    status: str
    source_id: str
    source_name: str | None = None
    source_type: str | None = None
    source_verified: bool | None = None
    valid_from: str | None = None
    valid_until: str | None = None
    recorded_at: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)
    raw_text: str
    confidence_score: float | None = None


class GeminiAnswerPayload(BaseModel):
    """Validated JSON response format required from Gemini answer generation."""

    answer: str = Field(..., min_length=1)
    cited_memory_ids: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    conflict_notes: list[str] = Field(default_factory=list)
    suggested_clarification: str | None = None


class CitationValidationSummary(BaseModel):
    """Report of server-side verification against retrieved evidence IDs."""

    valid: bool = True
    requested_ids: list[str] = Field(default_factory=list)
    verified_ids: list[str] = Field(default_factory=list)
    rejected_invalid_ids: list[str] = Field(default_factory=list)
    fallback_triggered: bool = False


class QueryAnswerResponse(BaseModel):
    """Full response returned by POST /api/query and POST /api/conversations/{id}/messages."""

    query_id: str
    conversation_id: str
    question: str
    answer: str
    intent: str
    structured_query: StructuredQuery
    citations: list[CitationItem] = Field(default_factory=list)
    selected_memories: list[RetrievedMemoryItem] = Field(default_factory=list)
    conflicting_memories: list[RetrievedMemoryItem] = Field(default_factory=list)
    scheduled_memories: list[RetrievedMemoryItem] = Field(default_factory=list)
    dependency_paths: list[dict[str, Any]] = Field(default_factory=list)
    decision_explanations: list[dict[str, Any]] = Field(default_factory=list)
    conflict_notes: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    clarification_needed: bool = False
    suggested_clarification: str | None = None
    insufficient_evidence: bool = False
    answer_mode: str = "gemini_grounded"  # gemini_grounded | deterministic_fallback | abstention
    citation_validation: CitationValidationSummary = Field(default_factory=CitationValidationSummary)
    retrieval_trace: RetrievalTrace | None = None
    retrieval_latency_ms: float = 0.0
    generation_latency_ms: float = 0.0
    processing_time_ms: float = 0.0


class MemoryEvidenceResponse(BaseModel):
    """Rich evidence drawer payload returned by GET /api/memory/{memory_id}/evidence."""

    memory: MemoryRecordResponse
    source: SourceResponse | None = None
    confidence: ConfidenceBreakdown
    version_chain: list[MemoryRecordResponse] = Field(default_factory=list)
    events: list[MemoryEventResponse] = Field(default_factory=list)
    conflicts: list[ConflictResponse] = Field(default_factory=list)
    decisions: list[MemoryDecisionResponse] = Field(default_factory=list)
    dependency_impact: DependencyImpactResponse | None = None
