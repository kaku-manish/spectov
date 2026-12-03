"""Memory CRUD, metadata update, archival, superseding, and history API routes."""

import asyncio

from fastapi import APIRouter, Query, Request, status

from backend.models.memory import (
    MemoryCreateRequest,
    MemoryEventResponse,
    MemoryHistoryResponse,
    MemoryListResponse,
    MemoryRecordResponse,
    MemoryStatus,
    MemorySupersedeRequest,
    MemorySupersedeResponse,
    MemoryUpdateRequest,
)
from backend.services.memory_service import MemoryService

router = APIRouter(prefix="/api/memory", tags=["Memories"])


def _get_service(request: Request) -> MemoryService:
    return request.app.state.memory_service


@router.post(
    "/add",
    response_model=MemoryRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a structured memory record",
)
async def add_memory(
    payload: MemoryCreateRequest, request: Request
) -> MemoryRecordResponse:
    """Validate and store a structured memory record in Neo4j with audit provenance."""
    service = _get_service(request)
    return await asyncio.to_thread(service.create_memory, payload)


@router.get(
    "/all",
    response_model=MemoryListResponse,
    summary="List memories with filtering and pagination",
)
async def list_memories(
    request: Request,
    search: str | None = Query(default=None, description="Filter by entity, property, value, or statement"),
    status_filter: MemoryStatus | None = Query(default=None, alias="status"),
    context: str | None = Query(default=None, description="Filter by context name, key, or ID"),
    source_id: str | None = Query(default=None),
    entity_id: str | None = Query(default=None),
    date_from: str | None = Query(default=None, description="Inclusive ISO start date filter on valid_from"),
    date_to: str | None = Query(default=None, description="Inclusive ISO end date filter on valid_from"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> MemoryListResponse:
    """Retrieve paginated memory records stored in Neo4j."""
    service = _get_service(request)
    return await asyncio.to_thread(
        service.list_memories,
        search=search,
        status=status_filter,
        context=context,
        source_id=source_id,
        entity_id=entity_id,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{memory_id}",
    response_model=MemoryRecordResponse,
    summary="Get a single memory record",
)
async def get_memory(memory_id: str, request: Request) -> MemoryRecordResponse:
    """Retrieve full details and provenance for a memory record."""
    service = _get_service(request)
    return await asyncio.to_thread(service.get_memory, memory_id)


@router.patch(
    "/{memory_id}",
    response_model=MemoryRecordResponse,
    summary="Update editable memory metadata",
)
async def update_memory_metadata(
    memory_id: str, payload: MemoryUpdateRequest, request: Request
) -> MemoryRecordResponse:
    """Update tags or metadata only; factual values and temporal bounds are immutable here."""
    service = _get_service(request)
    return await asyncio.to_thread(service.update_memory_metadata, memory_id, payload)


@router.delete(
    "/{memory_id}",
    response_model=MemoryRecordResponse,
    summary="Archive a memory record",
)
async def archive_memory(
    memory_id: str,
    request: Request,
    reason: str = Query(default="Archived via API", min_length=1, max_length=400),
) -> MemoryRecordResponse:
    """Non-destructively archive a memory while preserving historical and audit records."""
    service = _get_service(request)
    return await asyncio.to_thread(service.archive_memory, memory_id, reason)


@router.post(
    "/{memory_id}/supersede",
    response_model=MemorySupersedeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Supersede an existing memory with a newer temporal version",
)
async def supersede_memory(
    memory_id: str, payload: MemorySupersedeRequest, request: Request
) -> MemorySupersedeResponse:
    """Close an existing memory's validity window and link a new superseding version."""
    service = _get_service(request)
    return await asyncio.to_thread(service.supersede_memory, memory_id, payload)


@router.get(
    "/{memory_id}/history",
    response_model=MemoryHistoryResponse,
    summary="Retrieve version chain and audit history for a memory",
)
async def get_memory_history(memory_id: str, request: Request) -> MemoryHistoryResponse:
    """Return ordered SUPERSEDES version chain and MemoryEvent audit trail."""
    service = _get_service(request)
    return await asyncio.to_thread(service.get_memory_history, memory_id)


@router.get(
    "/{memory_id}/events",
    response_model=list[MemoryEventResponse],
    summary="Retrieve audit events for a memory",
)
async def get_memory_events(
    memory_id: str, request: Request
) -> list[MemoryEventResponse]:
    """Return all MemoryEvent audit records associated with a memory."""
    service = _get_service(request)
    return await asyncio.to_thread(service.get_memory_events, memory_id)
