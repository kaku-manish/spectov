"""Phase 4 memory decision audit inspection and confirmation execution routes."""

import asyncio

from fastapi import APIRouter, Query, Request, status

from backend.models.decision import (
    DecisionApplyRequest,
    DecisionApplyResponse,
    DecisionListResponse,
    DecisionOperation,
    MemoryDecisionResponse,
)
from backend.services.reasoning_service import ReasoningService
from backend.services.resolution_service import ResolutionService

router = APIRouter(prefix="/api/decisions", tags=["Phase 4 Decisions"])


def _get_reasoning_service(request: Request) -> ReasoningService:
    return request.app.state.reasoning_service


def _get_resolution_service(request: Request) -> ResolutionService:
    return request.app.state.resolution_service


@router.get(
    "",
    response_model=DecisionListResponse,
    summary="List persisted Phase 4 memory decisions",
)
async def list_decisions(
    request: Request,
    action: DecisionOperation | None = Query(default=None),
    execution_status: str | None = Query(default=None),
    entity: str | None = Query(default=None),
    conflict_type: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> DecisionListResponse:
    """Return paginated Phase 4 MemoryDecision records filterable by action, status, entity, conflict type, and date."""
    service = _get_reasoning_service(request)
    return await asyncio.to_thread(
        service.list_decisions,
        action=action,
        execution_status=execution_status,
        entity=entity,
        conflict_type=conflict_type,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{decision_id}",
    response_model=MemoryDecisionResponse,
    summary="Get full decision explanation, confidence breakdown, and execution status",
)
async def get_decision(decision_id: str, request: Request) -> MemoryDecisionResponse:
    """Retrieve a single Phase 4 MemoryDecision by ID."""
    service = _get_reasoning_service(request)
    return await asyncio.to_thread(service.get_decision, decision_id)


@router.post(
    "/{decision_id}/apply",
    response_model=DecisionApplyResponse,
    status_code=status.HTTP_200_OK,
    summary="Execute a confirmed Phase 4 decision against Neo4j and ChromaDB",
)
async def apply_decision(
    decision_id: str, payload: DecisionApplyRequest, request: Request
) -> DecisionApplyResponse:
    """Apply an ADD/UPDATE/MERGE/COEXIST/REPLACE/REJECT/DISPUTE/FLAG decision transactionally."""
    service = _get_resolution_service(request)
    return await asyncio.to_thread(service.apply_decision, decision_id, payload)
