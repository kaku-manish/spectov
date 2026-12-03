"""Source provenance schemas."""

from enum import Enum

from pydantic import BaseModel, Field, field_validator


class SourceCategory(str, Enum):
    """Supported provenance source categories."""

    OFFICIAL_DATABASE = "Official database"
    DEPLOYMENT_LOG = "Deployment log"
    VERIFIED_API = "Verified API"
    INTERNAL_DOCUMENTATION = "Internal documentation"
    AUTHENTICATED_USER = "Authenticated user"
    USER_STATEMENT = "User statement"
    UNVERIFIED_SOURCE = "Unverified source"


class SourceCreateRequest(BaseModel):
    """Payload to register a provenance source in Neo4j."""

    source_id: str | None = None
    source_name: str = Field(..., min_length=1, max_length=200)
    source_type: SourceCategory
    reliability_score: float | None = Field(default=None, ge=0.0, le=1.0)
    verified: bool = False
    description: str | None = None

    @field_validator("source_id", mode="before")
    @classmethod
    def clean_source_id(cls, value: object) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text if text else None

    @field_validator("source_name", mode="before")
    @classmethod
    def clean_source_name(cls, value: object) -> str:
        text = str(value or "").strip()
        if not text:
            raise ValueError("source_name must not be empty.")
        return text


class SourceResponse(BaseModel):
    """Stored Source node representation."""

    source_id: str
    source_name: str
    source_type: str
    reliability_score: float | None = None
    verified: bool = False
    description: str | None = None
    created_at: str
    memory_count: int = 0


class SourceListResponse(BaseModel):
    """List of configured sources."""

    items: list[SourceResponse]
    total: int
