"""Phase 4 reasoning evaluation, policy inspection, pending-review diagnostics, confidence, and impact routes."""

import asyncio

from fastapi import APIRouter, Query, Request

from backend.models.confidence import ConfidenceBreakdown
from backend.models.decision import (
    MemoryDecisionResponse,
    PendingReviewEvaluationResponse,
)
from backend.models.policy import ReasoningPolicyConfig
from backend.models.reasoning import DependencyImpactResponse, ReasoningEvaluateRequest
from backend.services.policy_service import PolicyService
from backend.services.reasoning_service import ReasoningService

router = APIRouter(prefix="/api", tags=["Phase 4 Reasoning & Decisions"])


def _get_reasoning_service(request: Request) -> ReasoningService:
    return request.app.state.reasoning_service


def _get_policy_service(request: Request) -> PolicyService:
    return request.app.state.policy_service


@router.post(
    "/reasoning/evaluate",
    response_model=MemoryDecisionResponse,
    summary="Run full Phase 4 reasoning evaluation without mutating active memories",
)
async def evaluate_reasoning(
    payload: ReasoningEvaluateRequest, request: Request
) -> MemoryDecisionResponse:
    """Evaluate contradiction, duplicate, temporal, context, provenance, dependency impact, and confidence."""
    service = _get_reasoning_service(request)
    return await asyncio.to_thread(service.evaluate_claim, payload, persist_decision=True)


@router.get(
    "/reasoning/policies",
    response_model=ReasoningPolicyConfig,
    summary="Inspect active Phase 4 confidence weights, thresholds, and provenance rules",
)
async def get_reasoning_policies(request: Request) -> ReasoningPolicyConfig:
    """Return the versioned Phase 4 reasoning policy configuration."""
    policy_service = _get_policy_service(request)
    return await asyncio.to_thread(policy_service.get_policy)


@router.get(
    "/reasoning/pending",
    response_model=PendingReviewEvaluationResponse,
    summary="Evaluate existing pending_review memories in read-only recommendation mode",
)
async def evaluate_pending_memories(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
) -> PendingReviewEvaluationResponse:
    """Inspect existing pending_review memories and return non-destructive Phase 4 action recommendations."""
    service = _get_reasoning_service(request)
    return await asyncio.to_thread(service.evaluate_pending_memories, limit=limit)


@router.get(
    "/memory/{memory_id}/confidence",
    response_model=ConfidenceBreakdown,
    summary="Retrieve explainable confidence factor breakdown for a memory",
)
async def get_memory_confidence(
    memory_id: str, request: Request
) -> ConfidenceBreakdown:
    """Compute transparent factor-by-factor heuristic evidence strength for a memory record."""
    service = _get_reasoning_service(request)
    return await asyncio.to_thread(service.get_memory_confidence, memory_id)


@router.get(
    "/memory/{memory_id}/impact",
    response_model=DependencyImpactResponse,
    summary="Identify entities potentially impacted via bounded DEPENDS_ON graph traversal",
)
async def get_memory_impact(
    memory_id: str,
    request: Request,
    max_depth: int | None = Query(default=None, ge=1, le=5),
) -> DependencyImpactResponse:
    """Return cycle-safe upstream dependent entities up to max_depth hops."""
    service = _get_reasoning_service(request)
    return await asyncio.to_thread(service.get_memory_impact, memory_id, max_depth=max_depth)
