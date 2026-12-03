"""Entity management and DEPENDS_ON relationship API routes."""

import asyncio

from fastapi import APIRouter, Query, Request, status

from backend.engines.entity_resolution import EntityResolutionEngine
from backend.models.analysis import EntityResolutionResult, EntityResolveRequest
from backend.models.entity import (
    DependencyCreateRequest,
    DependencyItemResponse,
    EntityCreateRequest,
    EntityDependenciesResponse,
    EntityListResponse,
    EntityResponse,
)
from backend.services.entity_service import EntityService

router = APIRouter(prefix="/api/entities", tags=["Entities & Dependencies"])


def _get_service(request: Request) -> EntityService:
    return request.app.state.entity_service


@router.post(
    "",
    response_model=EntityResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a canonical entity",
)
async def create_entity(
    payload: EntityCreateRequest, request: Request
) -> EntityResponse:
    """Register a canonical entity with deterministic normalization and optional aliases."""
    service = _get_service(request)
    return await asyncio.to_thread(service.create_entity, payload)


@router.get(
    "",
    response_model=EntityListResponse,
    summary="List registered entities",
)
async def list_entities(
    request: Request,
    search: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> EntityListResponse:
    """Return paginated entities stored in Neo4j."""
    service = _get_service(request)
    return await asyncio.to_thread(
        service.list_entities, search=search, limit=limit, offset=offset
    )


@router.get(
    "/{entity_id}",
    response_model=EntityResponse,
    summary="Get an entity by ID",
)
async def get_entity(entity_id: str, request: Request) -> EntityResponse:
    """Retrieve a single canonical entity."""
    service = _get_service(request)
    return await asyncio.to_thread(service.get_entity, entity_id)


@router.post(
    "/{entity_id}/dependencies",
    response_model=DependencyItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an entity dependency relationship",
)
async def create_entity_dependency(
    entity_id: str, payload: DependencyCreateRequest, request: Request
) -> DependencyItemResponse:
    """Create a directed DEPENDS_ON relationship from entity_id to target_entity_id."""
    service = _get_service(request)
    return await asyncio.to_thread(service.add_dependency, entity_id, payload)


@router.get(
    "/{entity_id}/dependencies",
    response_model=EntityDependenciesResponse,
    summary="Retrieve direct and transitive dependencies for an entity",
)
async def get_entity_dependencies(
    entity_id: str, request: Request
) -> EntityDependenciesResponse:
    """Return bounded outgoing (depends_on) and incoming (depended_by) dependencies."""
    service = _get_service(request)
    return await asyncio.to_thread(service.get_dependencies, entity_id)


@router.post(
    "/resolve",
    response_model=EntityResolutionResult,
    summary="Resolve an input entity name against existing canonical Neo4j entities",
)
async def resolve_entity(
    payload: EntityResolveRequest, request: Request
) -> EntityResolutionResult:
    """Run normalized exact, alias, lexical, and optional semantic entity matching."""
    resolver: EntityResolutionEngine = request.app.state.entity_resolution_engine
    return await asyncio.to_thread(
        resolver.resolve,
        payload.entity_name,
        entity_type=payload.entity_type,
        use_semantic=payload.use_semantic,
    )
