"""Phase 5 question answering, hybrid retrieval, trace inspection, and memory evidence routes."""

import asyncio

from fastapi import APIRouter, Request

from backend.models.answer import MemoryEvidenceResponse, QueryAnswerResponse
from backend.models.query import QueryRequest
from backend.models.retrieval import RetrievalResult, RetrievalTrace
from backend.services.answer_generation_service import AnswerGenerationService
from backend.services.conversation_service import ConversationService
from backend.services.retrieval_service import RetrievalService
from backend.services.retrieval_trace_service import RetrievalTraceService
from backend.utils.exceptions import NotFoundError

router = APIRouter(prefix="/api", tags=["Phase 5 Retrieval & Ask MemoryMesh"])


def _execute_query(request_obj: QueryRequest, app_state: object) -> QueryAnswerResponse:
    retrieval_service: RetrievalService = app_state.retrieval_service  # type: ignore[attr-defined]
    answer_service: AnswerGenerationService = app_state.answer_generation_service  # type: ignore[attr-defined]
    conversation_service: ConversationService = app_state.conversation_service  # type: ignore[attr-defined]

    conv = conversation_service.ensure_conversation(
        request_obj.conversation_id,
        first_question=request_obj.question,
    )
    retrieval = retrieval_service.retrieve(request_obj, conversation=conv)
    answer = answer_service.generate_answer(
        retrieval=retrieval,
        conversation_id=conv.conversation_id,
        include_sources=request_obj.include_sources,
        include_retrieval_trace=request_obj.include_retrieval_trace,
    )
    conversation_service.record_qa_exchange(
        conversation_id=conv.conversation_id,
        question=request_obj.question,
        response=answer,
    )
    return answer


@router.post(
    "/query",
    response_model=QueryAnswerResponse,
    summary="Ask MemoryMesh a natural-language question grounded in Neo4j and ChromaDB",
)
async def ask_memorymesh(
    payload: QueryRequest, request: Request
) -> QueryAnswerResponse:
    """Parse question, execute hybrid context/temporal/conflict retrieval, and return cited answer."""
    return await asyncio.to_thread(_execute_query, payload, request.app.state)


@router.post(
    "/query/retrieve",
    response_model=RetrievalResult,
    summary="Execute Phase 5 hybrid retrieval, eligibility filtering, ranking, and evidence assembly only",
)
async def retrieve_memory_evidence(
    payload: QueryRequest, request: Request
) -> RetrievalResult:
    """Return full retrieval results, candidates, exclusions, rankings, and trace without generation."""
    retrieval_service: RetrievalService = request.app.state.retrieval_service
    conversation_service: ConversationService = request.app.state.conversation_service
    conv = (
        conversation_service.get_conversation(payload.conversation_id)
        if payload.conversation_id
        else None
    )
    return await asyncio.to_thread(retrieval_service.retrieve, payload, conversation=conv)


@router.get(
    "/query/{query_id}/trace",
    response_model=RetrievalTrace,
    summary="Retrieve stage-by-stage explainable trace for a prior query",
)
async def get_query_trace(query_id: str, request: Request) -> RetrievalTrace:
    """Return recorded non-secret retrieval pipeline stages, counts, exclusions, and latency."""
    trace_service: RetrievalTraceService = request.app.state.retrieval_trace_service
    trace = await asyncio.to_thread(trace_service.get_trace, query_id)
    if trace is None:
        raise NotFoundError(f"Retrieval trace for query '{query_id}' not found.")
    return trace


@router.get(
    "/memory/{memory_id}/evidence",
    response_model=MemoryEvidenceResponse,
    summary="Retrieve full provenance, confidence breakdown, version chain, conflicts, decisions, and dependency impact",
)
async def get_memory_evidence(
    memory_id: str, request: Request
) -> MemoryEvidenceResponse:
    """Hydrate complete inspectable evidence drawer payload for a cited memory."""
    retrieval_service: RetrievalService = request.app.state.retrieval_service
    return await asyncio.to_thread(retrieval_service.get_memory_evidence, memory_id)
