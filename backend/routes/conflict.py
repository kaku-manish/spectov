"""Manual conflict registration and inspection API routes."""

import asyncio

from fastapi import APIRouter, Query, Request, status

from backend.models.conflict import (
    ConflictCreateRequest,
    ConflictListResponse,
    ConflictResolveRequest,
    ConflictResponse,
    ConflictStatus,
)
from backend.models.decision import MemoryDecisionResponse
from backend.services.graph_service import GraphService
from backend.services.reasoning_service import ReasoningService
from backend.services.resolution_service import ResolutionService

router = APIRouter(prefix="/api/conflicts", tags=["Conflicts"])


def _get_service(request: Request) -> GraphService:
    return request.app.state.graph_service


@router.post(
    "",
    response_model=ConflictResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Manually register a contradiction between two memories",
)
async def register_conflict(
    payload: ConflictCreateRequest, request: Request
) -> ConflictResponse:
    """Create a Conflict node, INVOLVES edges, CONTRADICTS relationship, and audit event."""
    service = _get_service(request)
    return await asyncio.to_thread(service.register_conflict, payload)


@router.get(
    "",
    response_model=ConflictListResponse,
    summary="List manually registered conflicts",
)
async def list_conflicts(
    request: Request,
    status_filter: ConflictStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ConflictListResponse:
    """Return registered conflicts with linked memory and source metadata."""
    service = _get_service(request)
    return await asyncio.to_thread(
        service.list_conflicts,
        status=status_filter.value if status_filter else None,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{conflict_id}",
    response_model=ConflictResponse,
    summary="Get conflict details by ID",
)
async def get_conflict(conflict_id: str, request: Request) -> ConflictResponse:
    """Retrieve a single Conflict node and its involved memories."""
    service = _get_service(request)
    return await asyncio.to_thread(service.get_conflict, conflict_id)


@router.get(
    "/{conflict_id}/evaluate",
    response_model=MemoryDecisionResponse,
    summary="Evaluate an existing conflict with Phase 4 reasoning",
)
async def evaluate_conflict(
    conflict_id: str, request: Request
) -> MemoryDecisionResponse:
    """Return read-only Phase 4 confidence, context, temporal, provenance, and resolution suggestion."""
    reasoning: ReasoningService = request.app.state.reasoning_service
    return await asyncio.to_thread(reasoning.evaluate_conflict, conflict_id)


@router.post(
    "/{conflict_id}/resolve",
    response_model=ConflictResponse,
    summary="Resolve a conflict transactionally via Conflict Center workflow",
)
async def resolve_conflict(
    conflict_id: str, payload: ConflictResolveRequest, request: Request
) -> ConflictResponse:
    """Execute one of the supported ConflictResolveAction options across Neo4j and ChromaDB."""
    resolution: ResolutionService = request.app.state.resolution_service
    return await asyncio.to_thread(resolution.resolve_conflict, conflict_id, payload)
