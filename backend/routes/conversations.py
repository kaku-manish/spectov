"""Phase 5 multi-turn Ask MemoryMesh conversation management routes."""

import asyncio

from fastapi import APIRouter, Request, status

from backend.models.answer import QueryAnswerResponse
from backend.models.conversation import (
    ConversationCreateRequest,
    ConversationDetailResponse,
    ConversationListResponse,
)
from backend.models.query import QueryRequest
from backend.routes.query import _execute_query
from backend.services.conversation_service import ConversationService

router = APIRouter(prefix="/api/conversations", tags=["Phase 5 Conversations"])


def _get_conv_service(request: Request) -> ConversationService:
    return request.app.state.conversation_service


@router.post(
    "",
    response_model=ConversationDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new isolated Ask MemoryMesh conversation session",
)
async def create_conversation(
    request: Request,
    payload: ConversationCreateRequest | None = None,
) -> ConversationDetailResponse:
    service = _get_conv_service(request)
    title = payload.title if payload else None
    return await asyncio.to_thread(service.create_conversation, title)


@router.get(
    "",
    response_model=ConversationListResponse,
    summary="List recent Ask MemoryMesh conversations",
)
async def list_conversations(request: Request) -> ConversationListResponse:
    service = _get_conv_service(request)
    return await asyncio.to_thread(service.list_conversations)


@router.get(
    "/{conversation_id}",
    response_model=ConversationDetailResponse,
    summary="Inspect a single Ask MemoryMesh conversation history",
)
async def get_conversation(
    conversation_id: str, request: Request
) -> ConversationDetailResponse:
    service = _get_conv_service(request)
    return await asyncio.to_thread(service.get_conversation, conversation_id)


@router.post(
    "/{conversation_id}/messages",
    response_model=QueryAnswerResponse,
    summary="Ask a question inside an existing conversation context",
)
async def send_conversation_message(
    conversation_id: str,
    payload: QueryRequest,
    request: Request,
) -> QueryAnswerResponse:
    """Verify conversation exists and answer using prior conversational entity/property/context."""
    scoped_payload = payload.model_copy(update={"conversation_id": conversation_id})
    return await asyncio.to_thread(_execute_query, scoped_payload, request.app.state)


@router.delete(
    "/{conversation_id}",
    summary="Delete an isolated Ask MemoryMesh conversation session",
)
async def delete_conversation(
    conversation_id: str, request: Request
) -> dict[str, str]:
    service = _get_conv_service(request)
    return await asyncio.to_thread(service.delete_conversation, conversation_id)
