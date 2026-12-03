"""Pydantic schemas for Memory records, temporal validation, superseding, and audit events."""

from datetime import date, datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class MemoryStatus(str, Enum):
    """Lifecycle states supported by MemoryMesh."""

    CURRENT = "current"
    HISTORICAL = "historical"
    DISPUTED = "disputed"
    REJECTED = "rejected"
    PENDING_REVIEW = "pending_review"
    SCHEDULED = "scheduled"
    ARCHIVED = "archived"


class AuditAction(str, Enum):
    """Audit event operations tracked transactionally."""

    CREATED = "CREATED"
    METADATA_UPDATED = "METADATA_UPDATED"
    SUPERSEDED = "SUPERSEDED"
    ARCHIVED = "ARCHIVED"
    RELATIONSHIP_CREATED = "RELATIONSHIP_CREATED"
    CONFLICT_REGISTERED = "CONFLICT_REGISTERED"
    # Phase 4 reasoning & decision audit actions
    REASONING_COMPLETED = "REASONING_COMPLETED"
    MEMORY_ADDED = "MEMORY_ADDED"
    DUPLICATE_MERGED = "DUPLICATE_MERGED"
    MEMORY_SUPERSEDED = "MEMORY_SUPERSEDED"
    FACT_CORRECTED = "FACT_CORRECTED"
    MEMORY_DISPUTED = "MEMORY_DISPUTED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    CLAIM_REJECTED = "CLAIM_REJECTED"
    CONFLICT_RESOLVED = "CONFLICT_RESOLVED"
    DEPENDENCY_IMPACT_IDENTIFIED = "DEPENDENCY_IMPACT_IDENTIFIED"


def parse_temporal_instant(raw_value: str | date | datetime | None) -> datetime | None:
    """Parse an ISO partial date (YYYY, YYYY-MM), full date, or datetime into UTC datetime."""
    if raw_value is None:
        return None
    if isinstance(raw_value, datetime):
        if raw_value.tzinfo is None:
            return raw_value.replace(tzinfo=timezone.utc)
        return raw_value.astimezone(timezone.utc)
    if isinstance(raw_value, date):
        return datetime(raw_value.year, raw_value.month, raw_value.day, tzinfo=timezone.utc)

    text = str(raw_value).strip()
    if not text:
        return None

    normalized = text[:-1] + "+00:00" if text.endswith("Z") else text
    try:
        if len(normalized) == 4 and normalized.isdigit():
            return datetime(int(normalized), 1, 1, tzinfo=timezone.utc)
        if len(normalized) == 7 and normalized[4] == "-":
            year_str, month_str = normalized.split("-")
            return datetime(int(year_str), int(month_str), 1, tzinfo=timezone.utc)
        if len(normalized) == 10 and normalized[4] == "-" and normalized[7] == "-":
            parsed_date = date.fromisoformat(normalized)
            return datetime(parsed_date.year, parsed_date.month, parsed_date.day, tzinfo=timezone.utc)
        parsed_dt = datetime.fromisoformat(normalized)
        if parsed_dt.tzinfo is None:
            return parsed_dt.replace(tzinfo=timezone.utc)
        return parsed_dt.astimezone(timezone.utc)
    except ValueError as exc:
        raise ValueError(
            f"Invalid ISO date/datetime value '{raw_value}'. Use YYYY, YYYY-MM, YYYY-MM-DD, or ISO-8601 UTC timestamp."
        ) from exc


def normalize_temporal_string(raw_value: str | date | datetime | None) -> str | None:
    """Validate and preserve partial ISO date precision ('YYYY', 'YYYY-MM', 'YYYY-MM-DD') or UTC ISO datetime."""
    if raw_value is None:
        return None
    text = str(raw_value).strip()
    if not text:
        return None
    parsed = parse_temporal_instant(text)
    if parsed is None:
        return None
    if (len(text) == 4 and text.isdigit()) or (len(text) == 7 and text[4] == "-"):
        return text
    if len(text) == 10 and text[4] == "-" and text[7] == "-":
        return text
    return parsed.isoformat().replace("+00:00", "Z")


def validate_temporal_bounds(valid_from: str | None, valid_until: str | None) -> None:
    """Enforce [valid_from, valid_until) interval: valid_until must be strictly after valid_from."""
    start_dt = parse_temporal_instant(valid_from)
    end_dt = parse_temporal_instant(valid_until)
    if start_dt is not None and end_dt is not None and end_dt <= start_dt:
        raise ValueError("valid_until must occur strictly after valid_from.")


def _coerce_value_string(value: object) -> str:
    if value is None:
        raise ValueError("value must not be null.")
    if isinstance(value, bool):
        return "true" if value else "false"
    text = str(value).strip()
    if not text:
        raise ValueError("value must not be empty.")
    return text


def _clean_tags(value: object) -> list[str]:
    if not value:
        return []
    cleaned: list[str] = []
    for item in value:  # type: ignore[union-attr]
        tag = str(item).strip()
        if tag and tag not in cleaned:
            cleaned.append(tag)
    return cleaned


class MemoryCreateRequest(BaseModel):
    """Request schema for POST /api/memory/add."""

    memory_id: str | None = None
    entity_id: str | None = None
    entity: str = Field(..., min_length=1, max_length=200)
    entity_type: str = Field(default="concept", min_length=1, max_length=80)
    property: str = Field(..., min_length=1, max_length=120)
    value: str | int | float | bool
    data_type: str = Field(default="string", min_length=1, max_length=40)
    context: dict[str, Any] = Field(default_factory=dict)
    raw_text: str = Field(..., min_length=1, max_length=2000)
    source_id: str = Field(..., min_length=1, max_length=120)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    valid_from: str | None = None
    valid_until: str | None = None
    event_time: str | None = None
    temporal_expression: str | None = None
    temporal_precision: str | None = None
    assertion_type: str | None = None
    previous_value: str | None = None
    analysis_id: str | None = None
    status: MemoryStatus = MemoryStatus.CURRENT
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("memory_id", "entity_id", mode="before")
    @classmethod
    def clean_optional_id(cls, value: object) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text if text else None

    @field_validator("entity", "entity_type", "property", "data_type", "raw_text", "source_id", mode="before")
    @classmethod
    def clean_required_strings(cls, value: object) -> str:
        text = str(value or "").strip()
        if not text:
            raise ValueError("Field must not be empty.")
        return text

    @field_validator("value", mode="before")
    @classmethod
    def normalize_value(cls, value: object) -> str:
        return _coerce_value_string(value)

    @field_validator("valid_from", "valid_until", mode="before")
    @classmethod
    def validate_dates(cls, value: object) -> str | None:
        return normalize_temporal_string(value)  # type: ignore[arg-type]

    @field_validator("tags", mode="before")
    @classmethod
    def normalize_tags(cls, value: object) -> list[str]:
        return _clean_tags(value)

    @model_validator(mode="after")
    def validate_interval(self) -> "MemoryCreateRequest":
        validate_temporal_bounds(self.valid_from, self.valid_until)
        return self


class MemoryUpdateRequest(BaseModel):
    """Restricted PATCH payload: only editable metadata/tags are permitted."""

    model_config = ConfigDict(extra="forbid")

    tags: list[str] | None = None
    metadata: dict[str, Any] | None = None
    reason: str = Field(default="Metadata updated via API", min_length=1, max_length=400)

    @field_validator("tags", mode="before")
    @classmethod
    def normalize_tags(cls, value: object) -> list[str] | None:
        if value is None:
            return None
        return _clean_tags(value)

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "MemoryUpdateRequest":
        if self.tags is None and self.metadata is None:
            raise ValueError("Provide at least one editable field: tags or metadata.")
        return self


class MemorySupersedeRequest(BaseModel):
    """Request payload to supersede an existing memory with a newer temporal version."""

    new_memory_id: str | None = None
    value: str | int | float | bool
    data_type: str | None = None
    raw_text: str = Field(..., min_length=1, max_length=2000)
    source_id: str = Field(..., min_length=1, max_length=120)
    context: dict[str, Any] | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    valid_from: str
    valid_until: str | None = None
    tags: list[str] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    reason: str = Field(default="Manual temporal superseding", min_length=1, max_length=400)

    @field_validator("new_memory_id", mode="before")
    @classmethod
    def clean_new_id(cls, value: object) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text if text else None

    @field_validator("value", mode="before")
    @classmethod
    def normalize_value(cls, value: object) -> str:
        return _coerce_value_string(value)

    @field_validator("valid_from", "valid_until", mode="before")
    @classmethod
    def validate_dates(cls, value: object) -> str | None:
        return normalize_temporal_string(value)  # type: ignore[arg-type]

    @field_validator("tags", mode="before")
    @classmethod
    def normalize_tags(cls, value: object) -> list[str] | None:
        if value is None:
            return None
        return _clean_tags(value)

    @model_validator(mode="after")
    def validate_new_interval(self) -> "MemorySupersedeRequest":
        validate_temporal_bounds(self.valid_from, self.valid_until)
        return self


class MemoryRecordResponse(BaseModel):
    """Complete Memory representation returned by REST APIs."""

    memory_id: str
    entity_id: str
    entity: str
    property: str
    value: str
    data_type: str
    context: dict[str, Any] = Field(default_factory=dict)
    context_id: str | None = None
    raw_text: str
    source_id: str
    source_name: str | None = None
    source_type: str | None = None
    source_verified: bool | None = None
    source_reliability: float | None = None
    confidence: float | None = None
    valid_from: str | None = None
    valid_until: str | None = None
    event_time: str | None = None
    temporal_expression: str | None = None
    temporal_precision: str | None = None
    assertion_type: str | None = None
    previous_value: str | None = None
    recorded_at: str
    updated_at: str | None = None
    status: MemoryStatus
    version: int = 1
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    vector_status: str = "pending_index"
    embedding_model: str | None = None
    analysis_id: str | None = None


class MemoryListResponse(BaseModel):
    """Paginated response for GET /api/memory/all."""

    items: list[MemoryRecordResponse]
    total: int
    limit: int
    offset: int
    has_more: bool


class MemoryEventResponse(BaseModel):
    """Audit event record from MemoryEvent nodes."""

    event_id: str
    action: str
    memory_id: str
    timestamp: str
    reason: str
    previous_status: str | None = None
    new_status: str | None = None
    previous_state: dict[str, Any] | None = None
    new_state: dict[str, Any] | None = None


class MemorySupersedeResponse(BaseModel):
    """Result of superseding an existing memory."""

    superseded_memory: MemoryRecordResponse
    new_memory: MemoryRecordResponse
    relationship_type: str = "SUPERSEDES"
    event: MemoryEventResponse


class MemoryHistoryResponse(BaseModel):
    """Version chain and audit trail for a memory."""

    memory_id: str
    entity_id: str
    entity: str
    property: str
    versions: list[MemoryRecordResponse]
    events: list[MemoryEventResponse]
