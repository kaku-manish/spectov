"""Pydantic schemas for manual conflict registration and tracking."""

from enum import Enum

from pydantic import BaseModel, Field, field_validator, model_validator

from backend.models.memory import MemoryRecordResponse


class ConflictStatus(str, Enum):
    """Supported conflict review statuses."""

    OPEN = "open"
    UNDER_REVIEW = "under_review"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class ConflictCreateRequest(BaseModel):
    """Request payload for POST /api/conflicts."""

    conflict_id: str | None = None
    existing_memory_id: str = Field(..., min_length=1)
    incoming_memory_id: str = Field(..., min_length=1)
    conflict_type: str = Field(default="contradiction", min_length=1, max_length=80)
    description: str = Field(..., min_length=1, max_length=1000)
    status: ConflictStatus = ConflictStatus.OPEN
    resolution: str | None = None
    mark_incoming_disputed: bool = False
    registration_mode: str = "manual"
    decision_id: str | None = None
    recommended_action: str | None = None
    recommended_resolution: str | None = None

    @field_validator("conflict_id", "resolution", mode="before")
    @classmethod
    def clean_optional(cls, value: object) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text if text else None

    @field_validator("existing_memory_id", "incoming_memory_id", "conflict_type", "description", mode="before")
    @classmethod
    def clean_required(cls, value: object) -> str:
        text = str(value or "").strip()
        if not text:
            raise ValueError("Field must not be empty.")
        return text

    @model_validator(mode="after")
    def prevent_self_conflict(self) -> "ConflictCreateRequest":
        if self.existing_memory_id == self.incoming_memory_id:
            raise ValueError("A memory cannot contradict itself.")
        return self


class ConflictResolveAction(str, Enum):
    """Supported conflict resolution actions in Conflict Center (Section 17)."""

    RETAIN_EXISTING = "retain_existing"
    ACCEPT_INCOMING_CORRECTION = "accept_incoming_correction"
    COEXIST_CONTEXTS = "coexist_contexts"
    REQUEST_MORE_EVIDENCE = "request_more_evidence"
    DISMISS_CLAIM = "dismiss_claim"


class ConflictResolveRequest(BaseModel):
    """Request payload for POST /api/conflicts/{conflict_id}/resolve."""

    action: ConflictResolveAction
    reason: str = Field(..., min_length=3, max_length=600)
    actor: str | None = Field(default="user", max_length=120)
    coexist_context: dict[str, str] | None = None
    confirm_replace: bool = False


class ConflictResponse(BaseModel):
    """Stored Conflict node plus linked memory details and Phase 4 evaluation."""

    conflict_id: str
    existing_memory_id: str
    incoming_memory_id: str
    conflict_type: str
    status: ConflictStatus
    description: str
    detected_at: str
    resolved_at: str | None = None
    resolution: str | None = None
    registration_mode: str = "manual"
    decision_id: str | None = None
    recommended_action: str | None = None
    recommended_resolution: str | None = None
    resolution_action: str | None = None
    actor: str | None = None
    existing_memory: MemoryRecordResponse | None = None
    incoming_memory: MemoryRecordResponse | None = None
    evaluation: dict | None = None


class ConflictListResponse(BaseModel):
    """Paginated list of registered conflicts."""

    items: list[ConflictResponse]
    total: int
    limit: int
    offset: int
