"""Source provenance registry API routes."""

import asyncio

from fastapi import APIRouter, Query, Request, status

from backend.models.memory import MemoryListResponse
from backend.models.source import SourceCreateRequest, SourceListResponse, SourceResponse
from backend.services.source_service import SourceService

router = APIRouter(prefix="/api/sources", tags=["Sources"])


def _get_service(request: Request) -> SourceService:
    return request.app.state.source_service


@router.post(
    "",
    response_model=SourceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a provenance source",
)
async def create_source(
    payload: SourceCreateRequest, request: Request
) -> SourceResponse:
    """Create a source record with explicit verification and reliability fields."""
    service = _get_service(request)
    return await asyncio.to_thread(service.create_source, payload)


@router.get(
    "",
    response_model=SourceListResponse,
    summary="List registered provenance sources",
)
async def list_sources(request: Request) -> SourceListResponse:
    """Return all sources registered in Neo4j."""
    service = _get_service(request)
    return await asyncio.to_thread(service.list_sources)


@router.get(
    "/{source_id}",
    response_model=SourceResponse,
    summary="Get source details by ID",
)
async def get_source(source_id: str, request: Request) -> SourceResponse:
    """Retrieve a single provenance source."""
    service = _get_service(request)
    return await asyncio.to_thread(service.get_source, source_id)


@router.get(
    "/{source_id}/memories",
    response_model=MemoryListResponse,
    summary="List memories derived from a source",
)
async def get_source_memories(
    source_id: str,
    request: Request,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> MemoryListResponse:
    """Retrieve all memories linked via DERIVED_FROM to the specified source."""
    service = _get_service(request)
    return await asyncio.to_thread(
        service.get_source_memories, source_id, limit=limit, offset=offset
    )
