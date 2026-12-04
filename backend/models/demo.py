"""Phase 6 Live Demo Lab schemas enforcing strict session isolation from primary storage."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from backend.models.analysis import (
    AnalysisPreviewResponse,
    ConfirmAnalysisResponse,
    ConfirmedFactInput,
)
from backend.models.answer import QueryAnswerResponse
from backend.models.conflict import ConflictResponse
from backend.models.decision import MemoryDecisionResponse
from backend.models.entity import EntityResponse
from backend.models.extraction import ExtractedRelationship
from backend.models.memory import MemoryRecordResponse
from backend.models.relationship import DashboardCounts, GraphResponse, TimelineResponse
from backend.models.source import SourceResponse


class DemoStepSpec(BaseModel):
    """Guided 8-step hackathon demonstration blueprint."""

    step_number: int
    title: str
    step_type: Literal["ingest", "query"]
    statement_or_question: str
    recommended_source_id: str | None = None
    recommended_source_label: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)
    effective_date: str | None = None
    expected_label: str
    explanation: str


class DemoStepExecution(BaseModel):
    """Recorded execution trace of one analyzed, confirmed, or queried demo action."""

    action_id: str
    step_number: int | None = None
    action_kind: Literal["analyze", "confirm", "query", "reset"]
    input_text: str
    expected_outcome: str | None = None
    actual_outcome: str
    matched_expected: bool | None = None
    used_gemini: bool = False
    note: str | None = None
    timestamp: str


class DemoSessionCreateRequest(BaseModel):
    """Payload for POST /api/demo/sessions."""

    label: str | None = Field(default=None, max_length=120)


class DemoAnalyzeRequest(BaseModel):
    """Payload for POST /api/demo/sessions/{session_id}/analyze."""

    text: str = Field(..., min_length=1, max_length=4000)
    source_id: str = Field(default="DEMO-SRC-DEPLOY", min_length=1, max_length=120)
    effective_date: str | None = None
    context: dict[str, Any] | None = None
    step_number: int | None = None
    expected_action: str | None = None


class DemoConfirmRequest(BaseModel):
    """Payload for POST /api/demo/sessions/{session_id}/confirm."""

    analysis_id: str
    idempotency_key: str
    source_id: str | None = None
    facts: list[ConfirmedFactInput] = Field(default_factory=list)
    relationships: list[ExtractedRelationship] = Field(default_factory=list)
    step_number: int | None = None
    expected_action: str | None = None


class DemoAskRequest(BaseModel):
    """Payload for POST /api/demo/sessions/{session_id}/ask."""

    question: str = Field(..., min_length=1, max_length=2000)
    as_of_date: str | None = None
    context_override: dict[str, Any] | None = None
    step_number: int | None = None
    expected_answer: str | None = None


class DemoAnalyzeResponse(BaseModel):
    """Response wrapper containing real analysis preview plus demo comparison metadata."""

    session_id: str
    used_gemini: bool = False
    extraction_mode: str = "gemini"  # gemini | deterministic_fallback
    preview: AnalysisPreviewResponse
    execution_note: str | None = None


class DemoConfirmResponse(BaseModel):
    """Response after applying confirmed demo decision in isolated namespace."""

    session_id: str
    confirmation: ConfirmAnalysisResponse
    actual_actions: list[str] = Field(default_factory=list)
    matched_expected: bool | None = None


class DemoAskResponse(BaseModel):
    """Response from isolated demo QA pipeline."""

    session_id: str
    answer_response: QueryAnswerResponse
    matched_expected: bool | None = None


class DemoSessionResponse(BaseModel):
    """Complete snapshot of an isolated Live Demo Lab namespace."""

    session_id: str
    label: str
    isolated_namespace: bool = True
    primary_db_untouched: bool = True
    created_at: str
    updated_at: str
    guided_steps: list[DemoStepSpec] = Field(default_factory=list)
    step_history: list[DemoStepExecution] = Field(default_factory=list)
    counts: DashboardCounts
    sources: list[SourceResponse] = Field(default_factory=list)
    entities: list[EntityResponse] = Field(default_factory=list)
    memories: list[MemoryRecordResponse] = Field(default_factory=list)
    conflicts: list[ConflictResponse] = Field(default_factory=list)
    decisions: list[MemoryDecisionResponse] = Field(default_factory=list)
    graph: GraphResponse
    timeline: TimelineResponse | None = None
