"""Health, service connectivity, embedding status, and vector index endpoints."""

import asyncio
from typing import Any

from fastapi import APIRouter, Query, Request

from backend.config import Settings
from backend.database.chroma_db import ChromaDatabase
from backend.database.neo4j_db import Neo4jDatabase
from backend.models.status import (
    HealthResponse,
    ServiceStatusEnum,
    ServiceStatusResponse,
    SystemStatusResponse,
)
from backend.repositories.memory_repository import MemoryRepository
from backend.services.embedding_service import EmbeddingService
from backend.services.gemini_service import GeminiService
from backend.services.vector_index_service import VectorIndexService
from backend.utils.exceptions import ServiceUnavailableError
from backend.utils.status_helpers import build_service_status, utc_now_iso

router = APIRouter(prefix="/api", tags=["Health & System Status"])


def _build_backend_status(settings: Settings) -> ServiceStatusResponse:
    """Build live status descriptor for the running FastAPI backend."""
    return build_service_status(
        service="backend",
        display_name="FastAPI Backend",
        status=ServiceStatusEnum.CONNECTED,
        configured=True,
        available=True,
        latency_ms=0.0,
        message="FastAPI backend service is running and responsive.",
        details={
            "version": settings.app_version,
            "environment": settings.app_env,
            "phase": settings.app_phase,
        },
    )


@router.get("/health", response_model=HealthResponse)
async def get_health(request: Request) -> HealthResponse:
    """Return core backend availability and application metadata."""
    settings: Settings = request.app.state.settings
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        phase=settings.app_phase,
        backend_available=True,
        initialization_status="initialized",
        timestamp=utc_now_iso(),
    )


@router.get("/settings/runtime")
async def get_runtime_settings(request: Request) -> dict[str, Any]:
    """Return read-only non-sensitive runtime configuration and policy parameters."""
    settings: Settings = request.app.state.settings
    emb_service: EmbeddingService | None = getattr(
        request.app.state, "embedding_service", None
    )
    return {
        "app_name": settings.app_name,
        "app_version": settings.app_version,
        "environment": settings.app_env,
        "phase": settings.app_phase,
        "gemini_model": settings.gemini_model,
        "gemini_configured": bool(settings.gemini_api_key),
        "neo4j_configured": bool(settings.neo4j_uri and settings.neo4j_password),
        "embedding_model": settings.embedding_model,
        "embedding_device": settings.embedding_device,
        "embedding_dimension": emb_service.dimension if emb_service else 384,
        "timezone": settings.app_timezone,
        "semantic_top_k": settings.semantic_top_k,
        "semantic_related_threshold": settings.semantic_related_threshold,
        "semantic_strong_threshold": settings.semantic_strong_threshold,
        "max_extraction_input_chars": settings.max_extraction_input_chars,
        "max_extracted_facts": settings.max_extracted_facts,
        "reasoning_policy": {
            "policy_version": settings.reasoning_policy_version,
            "reasoning_enabled": settings.reasoning_enabled,
            "auto_apply_decisions": settings.auto_apply_decisions,
            "confidence_high_threshold": settings.confidence_high_threshold,
            "confidence_medium_threshold": settings.confidence_medium_threshold,
            "dependency_max_depth": settings.dependency_max_depth,
        },
        "retrieval_policy": {
            "query_top_k": settings.query_top_k,
            "max_context_memories": settings.max_context_memories,
            "max_conversation_messages": settings.max_conversation_messages,
            "retrieval_graph_max_depth": settings.retrieval_graph_max_depth,
            "query_timeout_seconds": settings.query_timeout_seconds,
            "answer_generation_enabled": settings.answer_generation_enabled,
            "retrieval_trace_enabled": settings.retrieval_trace_enabled,
            "allow_general_knowledge_fallback": settings.allow_general_knowledge_fallback,
            "ranking_weights": {
                "semantic": settings.rank_semantic_weight,
                "entity": settings.rank_entity_weight,
                "property": settings.rank_property_weight,
                "context": settings.rank_context_weight,
                "temporal": settings.rank_temporal_weight,
                "evidence": settings.rank_evidence_weight,
            },
        },
    }


@router.get("/status/gemini", response_model=ServiceStatusResponse)
async def get_gemini_status(
    request: Request,
    refresh: bool = Query(default=False, description="Bypass server health cache for manual live probe"),
) -> ServiceStatusResponse:
    """Perform a live connectivity check against the Google Gemini API (cached briefly unless refresh=true)."""
    gemini_service: GeminiService = request.app.state.gemini_service
    if refresh:
        invalidate = getattr(gemini_service, "invalidate_health_cache", None)
        if callable(invalidate):
            invalidate()
    return await asyncio.to_thread(gemini_service.check_connection)


@router.get("/status/neo4j", response_model=ServiceStatusResponse)
async def get_neo4j_status(request: Request) -> ServiceStatusResponse:
    """Perform a live connectivity check against the Neo4j graph database."""
    neo4j_db: Neo4jDatabase = request.app.state.neo4j_db
    return await asyncio.to_thread(neo4j_db.check_connection)


@router.get("/status/chromadb", response_model=ServiceStatusResponse)
async def get_chromadb_status(request: Request) -> ServiceStatusResponse:
    """Perform a live connectivity check against persistent ChromaDB storage."""
    chroma_db: ChromaDatabase = request.app.state.chroma_db
    return await asyncio.to_thread(chroma_db.check_connection)


@router.get("/status/embeddings", response_model=ServiceStatusResponse)
async def get_embeddings_status(request: Request) -> ServiceStatusResponse:
    """Verify SentenceTransformer embedding model initialization and dimension."""
    embedding_service: EmbeddingService | None = getattr(
        request.app.state, "embedding_service", None
    )
    if embedding_service is None:
        return build_service_status(
            service="embeddings",
            display_name="Embedding Model",
            status=ServiceStatusEnum.NOT_CONFIGURED,
            configured=False,
            available=False,
            message="Embedding service is not initialized.",
        )
    return await asyncio.to_thread(embedding_service.check_connection)


@router.get("/index/status")
async def get_index_status(request: Request) -> dict[str, Any]:
    """Return ChromaDB collection readiness and Neo4j synchronization status."""
    vector_service: VectorIndexService = request.app.state.vector_index_service
    memory_repo: MemoryRepository = request.app.state.memory_repository
    embedding_service: EmbeddingService | None = getattr(
        request.app.state, "embedding_service", None
    )

    collection_stats = await asyncio.to_thread(vector_service.get_collection_stats)
    emb_status = embedding_service.get_status() if embedding_service else {}

    try:
        reconcile = await asyncio.to_thread(vector_service.reconcile, memory_repo)
        return {
            "synchronized": (
                reconcile["pending_index_count"] == 0
                and reconcile["failed_index_count"] == 0
                and reconcile["missing_in_chroma_count"] == 0
                and reconcile["stale_in_chroma_count"] == 0
                and reconcile["orphaned_in_chroma_count"] == 0
            ),
            "neo4j_available": True,
            "embedding_model": emb_status,
            **reconcile,
        }
    except ServiceUnavailableError as exc:
        return {
            "synchronized": False,
            "neo4j_available": False,
            "neo4j_error": exc.message,
            "embedding_model": emb_status,
            "collection": collection_stats,
            "neo4j_total": 0,
            "chroma_total": collection_stats.get("record_count", 0),
            "indexed_count": 0,
            "pending_index_count": 0,
            "failed_index_count": 0,
            "missing_in_chroma_count": 0,
            "stale_in_chroma_count": 0,
            "orphaned_in_chroma_count": 0,
        }


@router.post("/index/backfill")
async def trigger_index_backfill(request: Request) -> dict[str, Any]:
    """Controlled administrative endpoint to backfill pending/stale embeddings into ChromaDB."""
    settings: Settings = request.app.state.settings
    vector_service: VectorIndexService = request.app.state.vector_index_service
    memory_repo: MemoryRepository = request.app.state.memory_repository
    return await asyncio.to_thread(
        vector_service.backfill_pending_memories,
        memory_repo,
        include_stale=True,
        batch_size=settings.embedding_batch_size,
    )


@router.get("/status", response_model=SystemStatusResponse)
async def get_system_status(
    request: Request,
    refresh: bool = Query(default=False, description="Bypass cached Gemini status check"),
) -> SystemStatusResponse:
    """Check and aggregate status across backend, Gemini, Neo4j, ChromaDB, and Embeddings."""
    settings: Settings = request.app.state.settings
    gemini_service: GeminiService = request.app.state.gemini_service
    if refresh:
        invalidate = getattr(gemini_service, "invalidate_health_cache", None)
        if callable(invalidate):
            invalidate()
    neo4j_db: Neo4jDatabase = request.app.state.neo4j_db
    chroma_db: ChromaDatabase = request.app.state.chroma_db
    embedding_service: EmbeddingService | None = getattr(
        request.app.state, "embedding_service", None
    )

    coros = [
        asyncio.to_thread(gemini_service.check_connection),
        asyncio.to_thread(neo4j_db.check_connection),
        asyncio.to_thread(chroma_db.check_connection),
    ]
    if embedding_service is not None:
        coros.append(asyncio.to_thread(embedding_service.check_connection))

    results = await asyncio.gather(*coros)
    gemini_status, neo4j_status, chroma_status = results[0], results[1], results[2]
    emb_status = results[3] if len(results) > 3 else None

    backend_status = _build_backend_status(settings)
    services = {
        "backend": backend_status,
        "gemini": gemini_status,
        "neo4j": neo4j_status,
        "chromadb": chroma_status,
    }
    all_available = all(item.available for item in services.values()) and (
        emb_status is None or emb_status.available
    )

    return SystemStatusResponse(
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        phase=settings.app_phase,
        initialization_status="initialized",
        checked_at=utc_now_iso(),
        overall_status="healthy" if all_available else "degraded",
        services=services,
        embeddings=emb_status,
    )
