"""Semantic similarity search and related memory candidate API routes."""

import asyncio

from fastapi import APIRouter, Request

from backend.models.semantic_search import (
    RelatedSearchRequest,
    RelatedSearchResponse,
    SemanticSearchRequest,
    SemanticSearchResponse,
)
from backend.services.semantic_search_service import SemanticSearchService

router = APIRouter(prefix="/api/search", tags=["Semantic Search"])


def _get_service(request: Request) -> SemanticSearchService:
    return request.app.state.semantic_search_service


@router.post(
    "/semantic",
    response_model=SemanticSearchResponse,
    summary="Search memories by semantic similarity backed by ChromaDB and Neo4j",
)
async def semantic_search(
    payload: SemanticSearchRequest, request: Request
) -> SemanticSearchResponse:
    """Embed query text, search ChromaDB, and return authoritative Neo4j memories with similarity scores."""
    service = _get_service(request)
    return await asyncio.to_thread(service.search_semantic, payload)


@router.post(
    "/related",
    response_model=RelatedSearchResponse,
    summary="Find existing memories related to an incoming structured candidate",
)
async def related_memories(
    payload: RelatedSearchRequest, request: Request
) -> RelatedSearchResponse:
    """Combine vector search and Neo4j entity/property lookup to compare related memories."""
    service = _get_service(request)
    return await asyncio.to_thread(service.find_related_memories, payload)
