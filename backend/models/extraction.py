"""Pydantic schemas for Gemini natural-language fact and relationship extraction."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class AssertionType(str, Enum):
    """Epistemic framing preserved during extraction without deciding truth."""

    AFFIRMED = "affirmed"
    UNCERTAIN = "uncertain"
    NEGATED = "negated"
    CONDITIONAL = "conditional"
    SCHEDULED = "scheduled"


class TemporalPrecision(str, Enum):
    """Granularity of extracted temporal bounds."""

    DAY = "day"
    MONTH = "month"
    YEAR = "year"
    RELATIVE = "relative"
    UNKNOWN = "unknown"
    NONE = "none"


class ExtractedFact(BaseModel):
    """Structured factual memory candidate produced by AI extraction & normalization."""

    fact_id: str = ""
    entity: str | None = None
    entity_type: str | None = None
    property: str | None = None
    raw_property: str | None = None
    value: str | None = None
    raw_value: str | None = None
    data_type: str = "string"
    previous_value: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)
    event_type: str | None = None
    event_time: str | None = None
    valid_from: str | None = None
    valid_until: str | None = None
    temporal_expression: str | None = None
    temporal_precision: TemporalPrecision = TemporalPrecision.NONE
    assertion_type: AssertionType = AssertionType.AFFIRMED
    raw_text: str = ""
    evidence_text: str | None = None
    missing_fields: list[str] = Field(default_factory=list)
    ambiguities: list[str] = Field(default_factory=list)
    property_cardinality: str = "unknown"

    @field_validator("value", "raw_value", "previous_value", "entity", "property", "raw_property", mode="before")
    @classmethod
    def coerce_optional_str(cls, val: object) -> str | None:
        if val is None:
            return None
        if isinstance(val, bool):
            return "true" if val else "false"
        text = str(val).strip()
        return text if text else None

    @field_validator("temporal_precision", mode="before")
    @classmethod
    def normalize_precision(cls, val: object) -> str:
        if not val:
            return "none"
        lowered = str(val).strip().lower()
        return lowered if lowered in {p.value for p in TemporalPrecision} else "unknown"

    @field_validator("assertion_type", mode="before")
    @classmethod
    def normalize_assertion(cls, val: object) -> str:
        if not val:
            return "affirmed"
        lowered = str(val).strip().lower()
        return lowered if lowered in {a.value for a in AssertionType} else "affirmed"

    @field_validator("context", mode="before")
    @classmethod
    def normalize_context(cls, val: object) -> dict[str, Any]:
        return dict(val) if isinstance(val, dict) else {}

    @field_validator("missing_fields", "ambiguities", mode="before")
    @classmethod
    def normalize_str_list(cls, val: object) -> list[str]:
        if not val or not isinstance(val, list):
            return []
        return [str(x).strip() for x in val if str(x).strip()]


class ExtractedRelationship(BaseModel):
    """Explicit dependency or support relationship extracted from text."""

    source_entity: str
    relationship_type: str = "DEPENDS_ON"
    target_entity: str
    evidence_text: str | None = None

    @field_validator("source_entity", "target_entity", mode="before")
    @classmethod
    def clean_entity_ref(cls, val: object) -> str:
        return str(val or "").strip()

    @field_validator("relationship_type", mode="before")
    @classmethod
    def normalize_rel_type(cls, val: object) -> str:
        cleaned = str(val or "DEPENDS_ON").strip().upper().replace(" ", "_")
        return cleaned or "DEPENDS_ON"


class ExtractionResult(BaseModel):
    """Complete structured output from the Gemini extraction engine."""

    facts: list[ExtractedFact] = Field(default_factory=list)
    relationships: list[ExtractedRelationship] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
