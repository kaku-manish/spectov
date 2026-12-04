"""Timeline and database-driven dashboard summary API routes."""

import asyncio

from fastapi import APIRouter, Query, Request

from backend.models.relationship import DashboardResponse, TimelineResponse
from backend.services.graph_service import GraphService

router = APIRouter(prefix="/api", tags=["Timeline & Dashboard"])


def _get_service(request: Request) -> GraphService:
    return request.app.state.graph_service


@router.get(
    "/timeline/{entity_id}",
    response_model=TimelineResponse,
    summary="Retrieve chronological memory timeline for an entity",
)
async def get_entity_timeline(
    entity_id: str,
    request: Request,
    context: str | None = Query(default=None, description="Optional context filter"),
) -> TimelineResponse:
    """Return ordered historical, current, and scheduled memory versions for an entity."""
    service = _get_service(request)
    return await asyncio.to_thread(service.get_entity_timeline, entity_id, context)


@router.get(
    "/dashboard",
    response_model=DashboardResponse,
    summary="Retrieve real database-driven dashboard counts and audit activity",
)
async def get_dashboard(request: Request) -> DashboardResponse:
    """Return live memory, entity, source, conflict, indexing, analysis, and query metrics."""
    service = _get_service(request)
    analysis_service = getattr(request.app.state, "memory_analysis_service", None)
    analysis_metrics = analysis_service.get_analytics() if analysis_service else None
    trace_service = getattr(request.app.state, "retrieval_trace_service", None)
    query_metrics = trace_service.get_query_metrics() if trace_service else None
    return await asyncio.to_thread(service.get_dashboard, analysis_metrics, query_metrics)
