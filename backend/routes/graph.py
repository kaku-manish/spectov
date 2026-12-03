"""Knowledge graph retrieval and vector reconciliation API routes."""

import asyncio

from fastapi import APIRouter, Request

from backend.models.relationship import GraphResponse
from backend.services.graph_service import GraphService
from backend.services.vector_index_service import VectorIndexService

router = APIRouter(prefix="/api", tags=["Knowledge Graph & Index"])


@router.get(
    "/graph",
    response_model=GraphResponse,
    summary="Retrieve full knowledge graph for visualization",
)
async def get_full_graph(request: Request) -> GraphResponse:
    """Return Entity, Memory, Source, Context, and Conflict nodes and edges."""
    service: GraphService = request.app.state.graph_service
    return await asyncio.to_thread(service.get_graph, None)


@router.get(
    "/graph/{entity_id}",
    response_model=GraphResponse,
    summary="Retrieve knowledge subgraph centered on an entity",
)
async def get_entity_graph(entity_id: str, request: Request) -> GraphResponse:
    """Return nodes and relationships connected to the specified entity."""
    service: GraphService = request.app.state.graph_service
    return await asyncio.to_thread(service.get_graph, entity_id)


@router.get(
    "/vector/reconcile",
    summary="Inspect Neo4j vs ChromaDB vector index reconciliation",
)
async def reconcile_vector_index(request: Request) -> dict:
    """Detect pending_index, missing, stale, or orphaned vector records against Neo4j."""
    vector_service: VectorIndexService = request.app.state.vector_index_service
    memory_repo = request.app.state.memory_repository
    return await asyncio.to_thread(vector_service.reconcile, memory_repo)
