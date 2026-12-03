"""Phase 4 explainable memory decision schemas."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from backend.models.confidence import ConfidenceBreakdown
from backend.models.memory import MemoryRecordResponse
from backend.models.reasoning import (
    ConflictClassification,
    ContextReasoningResult,
    ContradictionAssessment,
    DependencyImpactItem,
    DuplicateAssessment,
    ProvenanceAssessment,
    TemporalReasoningResult,
)


class DecisionOperation(str, Enum):
    """Supported Phase 4 intelligent memory operations."""

    ADD = "ADD"
    UPDATE = "UPDATE"
    MERGE = "MERGE"
    COEXIST = "COEXIST"
    REPLACE = "REPLACE"
    REJECT = "REJECT"
    DISPUTE = "DISPUTE"
    FLAG = "FLAG"


class ProposedGraphOperation(BaseModel):
    """Structured preview of graph & vector mutations implied by a decision."""

    operation_type: str
    target_id: str | None = None
    description: str
    details: dict[str, Any] = Field(default_factory=dict)


class MemoryDecisionResponse(BaseModel):
    """Full explainable Phase 4 reasoning output & persisted decision summary."""

    decision_id: str
    recommended_action: DecisionOperation
    selected_action: DecisionOperation | None = None
    conflict_type: ConflictClassification
    incoming_memory: dict[str, Any]
    matched_memory_ids: list[str] = Field(default_factory=list)
    reason_codes: list[str] = Field(default_factory=list)
    explanation: str
    confidence: ConfidenceBreakdown
    requires_review: bool = True
    proposed_operations: list[ProposedGraphOperation] = Field(default_factory=list)
    affected_entities: list[DependencyImpactItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    policy_version: str = "1.0"
    execution_status: str = "pending_review"  # pending_review | applied | flagged | rejected
    created_at: str | None = None
    executed_at: str | None = None
    actor: str | None = None
    resulting_memory_ids: list[str] = Field(default_factory=list)
    created_conflict_ids: list[str] = Field(default_factory=list)
    reasoning_latency_ms: float = 0.0
    context_assessment: ContextReasoningResult | None = None
    temporal_assessment: TemporalReasoningResult | None = None
    duplicate_assessment: DuplicateAssessment | None = None
    contradiction_assessment: ContradictionAssessment | None = None
    provenance_assessment: ProvenanceAssessment | None = None


class DecisionApplyRequest(BaseModel):
    """Payload for POST /api/decisions/{decision_id}/apply."""

    selected_action: DecisionOperation | None = None
    target_memory_id: str | None = None
    source_id: str | None = None
    reason: str | None = Field(default=None, max_length=500)
    actor: str | None = Field(default="user", max_length=120)
    confirm_replace: bool = False
    idempotency_key: str | None = Field(default=None, max_length=120)


class DecisionApplyResponse(BaseModel):
    """Result returned after executing a Phase 4 memory decision transactionally."""

    decision: MemoryDecisionResponse
    applied_action: DecisionOperation
    stored_memories: list[MemoryRecordResponse] = Field(default_factory=list)
    superseded_memory: MemoryRecordResponse | None = None
    corrected_memory: MemoryRecordResponse | None = None
    conflict_id: str | None = None
    affected_entities: list[DependencyImpactItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class DecisionListResponse(BaseModel):
    """Paginated list of persisted MemoryDecision records."""

    items: list[MemoryDecisionResponse]
    total: int
    limit: int
    offset: int
    has_more: bool


class PendingReviewEvaluationItem(BaseModel):
    """Dry-run or interactive Phase 4 recommendation for an existing pending_review memory."""

    memory: MemoryRecordResponse
    decision: MemoryDecisionResponse


class PendingReviewEvaluationResponse(BaseModel):
    """Response for GET /api/reasoning/pending."""

    total: int
    items: list[PendingReviewEvaluationItem] = Field(default_factory=list)
