"""Phase 6 Live Demo Lab routes enforcing isolated per-session sandbox execution."""

import asyncio

from fastapi import APIRouter, Request, status

from backend.models.demo import (
    DemoAnalyzeRequest,
    DemoAnalyzeResponse,
    DemoAskRequest,
    DemoAskResponse,
    DemoConfirmRequest,
    DemoConfirmResponse,
    DemoSessionCreateRequest,
    DemoSessionResponse,
)
from backend.services.demo_service import DemoService

router = APIRouter(prefix="/api/demo", tags=["Phase 6 Live Demo Lab"])


def _get_service(request: Request) -> DemoService:
    return request.app.state.demo_service


@router.post(
    "/sessions",
    response_model=DemoSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an isolated Live Demo Lab session",
)
async def create_demo_session(
    request: Request,
    payload: DemoSessionCreateRequest | None = None,
) -> DemoSessionResponse:
    service = _get_service(request)
    label = payload.label if payload else None
    return await asyncio.to_thread(service.create_session, label)


@router.get(
    "/sessions/{session_id}",
    response_model=DemoSessionResponse,
    summary="Retrieve isolated demo state, graph, timeline, conflicts, and decisions",
)
async def get_demo_session(
    session_id: str, request: Request
) -> DemoSessionResponse:
    service = _get_service(request)
    return await asyncio.to_thread(service.get_session, session_id)


@router.post(
    "/sessions/{session_id}/analyze",
    response_model=DemoAnalyzeResponse,
    summary="Run real extraction & Phase 4 reasoning inside the isolated demo namespace",
)
async def analyze_demo_step(
    session_id: str, payload: DemoAnalyzeRequest, request: Request
) -> DemoAnalyzeResponse:
    service = _get_service(request)
    return await asyncio.to_thread(service.analyze, session_id, payload)


@router.post(
    "/sessions/{session_id}/confirm",
    response_model=DemoConfirmResponse,
    summary="Confirm and apply a demo reasoning decision inside the isolated demo namespace",
)
async def confirm_demo_step(
    session_id: str, payload: DemoConfirmRequest, request: Request
) -> DemoConfirmResponse:
    service = _get_service(request)
    return await asyncio.to_thread(service.confirm, session_id, payload)


@router.post(
    "/sessions/{session_id}/ask",
    response_model=DemoAskResponse,
    summary="Ask an evidence-based question over the isolated demo graph",
)
async def ask_demo_question(
    session_id: str, payload: DemoAskRequest, request: Request
) -> DemoAskResponse:
    service = _get_service(request)
    return await asyncio.to_thread(service.ask, session_id, payload)


@router.post(
    "/sessions/{session_id}/reset",
    response_model=DemoSessionResponse,
    summary="Reset ONLY the specified isolated demo session",
)
async def reset_demo_session(
    session_id: str, request: Request
) -> DemoSessionResponse:
    service = _get_service(request)
    return await asyncio.to_thread(service.reset_session, session_id)


@router.delete(
    "/sessions/{session_id}",
    summary="Delete an isolated demo session and release its temp vector store",
)
async def delete_demo_session(
    session_id: str, request: Request
) -> dict[str, str]:
    service = _get_service(request)
    return await asyncio.to_thread(service.delete_session, session_id)
