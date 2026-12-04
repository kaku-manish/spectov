"""Phase 5 multi-turn conversation session and message schemas (strictly isolated from factual memory)."""

from typing import Any

from pydantic import BaseModel, Field

from backend.models.query import QueryIntent, TemporalScope


class ConversationMessage(BaseModel):
    """Single user or assistant turn in a local Ask MemoryMesh conversation session."""

    message_id: str
    conversation_id: str
    role: str  # "user" | "assistant"
    content: str
    query_id: str | None = None
    intent: QueryIntent | None = None
    resolved_entities: list[str] = Field(default_factory=list)
    resolved_entity_ids: list[str] = Field(default_factory=list)
    resolved_properties: list[str] = Field(default_factory=list)
    context: dict[str, Any] = Field(default_factory=dict)
    temporal_scope: TemporalScope | None = None
    cited_memory_ids: list[str] = Field(default_factory=list)
    answer_summary: dict[str, Any] = Field(default_factory=dict)
    timestamp: str


class ConversationCreateRequest(BaseModel):
    """Payload for POST /api/conversations."""

    title: str | None = Field(default=None, max_length=200)


class ConversationSummary(BaseModel):
    """Compact conversation listing item."""

    conversation_id: str
    title: str
    message_count: int = 0
    last_question: str | None = None
    active_entities: list[str] = Field(default_factory=list)
    created_at: str
    updated_at: str


class ConversationDetailResponse(BaseModel):
    """Full conversation history for GET /api/conversations/{conversation_id}."""

    conversation_id: str
    title: str
    messages: list[ConversationMessage] = Field(default_factory=list)
    active_entities: list[str] = Field(default_factory=list)
    active_properties: list[str] = Field(default_factory=list)
    active_context: dict[str, Any] = Field(default_factory=dict)
    created_at: str
    updated_at: str


class ConversationListResponse(BaseModel):
    """List of active Ask MemoryMesh conversations."""

    items: list[ConversationSummary] = Field(default_factory=list)
    total: int = 0
