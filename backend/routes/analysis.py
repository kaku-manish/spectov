"""AI natural-language memory analysis preview and confirmation API routes."""

import asyncio

from fastapi import APIRouter, Request, status

from backend.models.analysis import (
    AnalysisPreviewResponse,
    AnalyzeMemoryRequest,
    ConfirmAnalysisRequest,
    ConfirmAnalysisResponse,
)
from backend.services.memory_analysis_service import MemoryAnalysisService

router = APIRouter(prefix="/api", tags=["AI Memory Analysis"])


def _get_service(request: Request) -> MemoryAnalysisService:
    return request.app.state.memory_analysis_service


@router.post(
    "/memory/analyze",
    response_model=AnalysisPreviewResponse,
    summary="Analyze natural-language memory text without mutating databases",
)
async def analyze_memory(
    payload: AnalyzeMemoryRequest, request: Request
) -> AnalysisPreviewResponse:
    """Extract structured facts, resolve entities, and match related memories in read-only preview mode."""
    service = _get_service(request)
    return await asyncio.to_thread(service.analyze, payload)


@router.post(
    "/memory/confirm",
    response_model=ConfirmAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Confirm and persist reviewed AI-extracted memories",
)
async def confirm_memory(
    payload: ConfirmAnalysisRequest, request: Request
) -> ConfirmAnalysisResponse:
    """Validate confirmed facts/relationships, store in Neo4j as pending_review, and index in ChromaDB."""
    service = _get_service(request)
    return await asyncio.to_thread(service.confirm, payload)


@router.get(
    "/analysis/{analysis_id}",
    response_model=AnalysisPreviewResponse,
    summary="Retrieve a stored read-only analysis session preview",
)
async def get_analysis(
    analysis_id: str, request: Request
) -> AnalysisPreviewResponse:
    """Return an active non-expired AI extraction preview by analysis_id."""
    service = _get_service(request)
    return await asyncio.to_thread(service.get_analysis, analysis_id)
