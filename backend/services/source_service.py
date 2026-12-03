"""Provenance source registry service."""

from uuid import uuid4

from backend.models.memory import MemoryListResponse
from backend.models.source import (
    SourceCreateRequest,
    SourceListResponse,
    SourceResponse,
)
from backend.repositories.memory_repository import MemoryRepository
from backend.repositories.source_repository import SourceRepository
from backend.utils.exceptions import DuplicateResourceError, NotFoundError
from backend.utils.status_helpers import utc_now_iso


class SourceService:
    """Manages provenance sources and verifies source ownership of memories."""

    def __init__(
        self,
        source_repo: SourceRepository,
        memory_repo: MemoryRepository | None = None,
    ) -> None:
        self._repo = source_repo
        self._memory_repo = memory_repo

    @staticmethod
    def _new_source_id() -> str:
        return f"SRC-{uuid4().hex[:10].upper()}"

    def create_source(self, payload: SourceCreateRequest) -> SourceResponse:
        """Register a new provenance source while preserving explicit verification status."""
        source_id = payload.source_id or self._new_source_id()
        if self._repo.get_by_id(source_id) is not None:
            raise DuplicateResourceError(
                f"Source with source_id '{source_id}' already exists."
            )

        return self._repo.create(
            source_id=source_id,
            source_name=payload.source_name,
            source_type=payload.source_type.value,
            reliability_score=payload.reliability_score,
            verified=payload.verified,
            description=payload.description,
            created_at=utc_now_iso(),
        )

    def get_source(self, source_id: str) -> SourceResponse:
        """Return a source by ID or raise NotFoundError."""
        source = self._repo.get_by_id(source_id)
        if source is None:
            raise NotFoundError(f"Source '{source_id}' not found.")
        return source

    def list_sources(self) -> SourceListResponse:
        """Return all registered provenance sources."""
        items = self._repo.list_sources()
        return SourceListResponse(items=items, total=len(items))

    def get_source_memories(
        self,
        source_id: str,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> MemoryListResponse:
        """Retrieve all memories derived from the specified source."""
        self.get_source(source_id)
        if self._memory_repo is None:
            return MemoryListResponse(
                items=[], total=0, limit=limit, offset=offset, has_more=False
            )
        items, total = self._memory_repo.list_memories(
            source_id=source_id, limit=limit, offset=offset
        )
        return MemoryListResponse(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + len(items)) < total,
        )
