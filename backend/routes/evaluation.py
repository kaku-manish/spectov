"""Phase 6 & Phase 7 Evaluation API endpoints serving benchmark results and exports."""

import asyncio
from typing import Any, Literal

from fastapi import APIRouter, Query, Request
from fastapi.responses import Response

from backend.services.evaluation_service import EvaluationService

router = APIRouter(prefix="/api/evaluation", tags=["Phase 6 & 7 Evaluation"])


def _get_service(request: Request) -> EvaluationService:
    return request.app.state.evaluation_service


@router.get("/latest", summary="Retrieve latest measured Phase 4, 5, and 7 benchmark metrics")
async def get_latest_evaluation(request: Request) -> dict[str, Any]:
    """Return latest measured evaluation metrics or explicit 'not_evaluated'."""
    service = _get_service(request)
    return await asyncio.to_thread(service.get_latest)


@router.post("/run", summary="Run benchmark suites in isolated evaluation stores")
async def run_evaluation(
    request: Request,
    scope: Literal["quick", "phase7"] = Query(default="quick"),
) -> dict[str, Any]:
    """Execute real evaluation benchmarks cleanly in isolated stores."""
    service = _get_service(request)
    return await asyncio.to_thread(service.run_latest, scope)


@router.get("/export", summary="Export measured evaluation report in JSON, CSV, or Markdown")
async def export_evaluation(
    request: Request,
    format: Literal["json", "csv", "markdown"] = Query(default="json"),
) -> Response:
    """Download non-secret evaluation metrics and failure breakdown."""
    service = _get_service(request)
    body, media_type, filename = await asyncio.to_thread(service.export_results, format)
    return Response(
        content=body,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
