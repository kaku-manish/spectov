"""Entity schemas and deterministic normalization helpers."""

import re

from pydantic import BaseModel, Field, field_validator


def normalize_entity_name(name: str) -> str:
    """Deterministically normalize entity names (e.g. 'Server A', 'server-a', 'SERVER A' -> 'server a')."""
    cleaned = re.sub(r"[-_]+", " ", name.strip().lower())
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned


class EntityCreateRequest(BaseModel):
    """Payload to register or resolve a canonical entity."""

    entity_id: str | None = None
    canonical_name: str = Field(..., min_length=1, max_length=200)
    entity_type: str = Field(default="concept", min_length=1, max_length=80)
    aliases: list[str] = Field(default_factory=list)
    description: str | None = None

    @field_validator("entity_id", mode="before")
    @classmethod
    def clean_entity_id(cls, value: object) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text if text else None

    @field_validator("canonical_name", "entity_type", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> str:
        text = str(value or "").strip()
        if not text:
            raise ValueError("Value must not be empty.")
        return text

    @field_validator("aliases", mode="before")
    @classmethod
    def clean_aliases(cls, value: object) -> list[str]:
        if not value:
            return []
        result: list[str] = []
        for item in value:  # type: ignore[union-attr]
            text = str(item).strip()
            if text and text not in result:
                result.append(text)
        return result


class EntityResponse(BaseModel):
    """Stored Entity node representation."""

    entity_id: str
    canonical_name: str
    normalized_name: str
    entity_type: str
    aliases: list[str] = Field(default_factory=list)
    description: str | None = None
    created_at: str
    memory_count: int = 0


class EntityListResponse(BaseModel):
    """Paginated list of entities."""

    items: list[EntityResponse]
    total: int
    limit: int
    offset: int


class DependencyCreateRequest(BaseModel):
    """Payload to link a dependency between two entities: source DEPENDS_ON target."""

    target_entity_id: str = Field(..., min_length=1)
    relationship_type: str = Field(default="DEPENDS_ON", min_length=1)
    description: str | None = None

    @field_validator("target_entity_id", mode="before")
    @classmethod
    def strip_target(cls, value: object) -> str:
        text = str(value or "").strip()
        if not text:
            raise ValueError("target_entity_id is required.")
        return text


class DependencyItemResponse(BaseModel):
    """Directed or transitive dependency record."""

    source_entity_id: str
    source_name: str
    target_entity_id: str
    target_name: str
    relationship_type: str = "DEPENDS_ON"
    depth: int = 1
    description: str | None = None


class EntityDependenciesResponse(BaseModel):
    """Outgoing and incoming dependencies for an entity."""

    entity_id: str
    canonical_name: str
    depends_on: list[DependencyItemResponse] = Field(default_factory=list)
    depended_by: list[DependencyItemResponse] = Field(default_factory=list)
