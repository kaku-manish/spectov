"""Shared helper utilities for status checks, timing, and error sanitization."""

import re
import time
from collections.abc import Iterable
from datetime import datetime, timezone
from typing import Any

from backend.models.status import ServiceStatusEnum, ServiceStatusResponse

_URL_CREDENTIALS_RE = re.compile(r"(://[^:/@\s]+):([^@\s]+)@")


def utc_now_iso() -> str:
    """Return the current UTC timestamp formatted as ISO-8601."""
    return datetime.now(timezone.utc).isoformat()


def elapsed_ms(start_perf: float) -> float:
    """Compute elapsed milliseconds since start_perf rounded to two decimals."""
    return round((time.perf_counter() - start_perf) * 1000.0, 2)


def sanitize_error_message(
    raw_message: str,
    secrets: Iterable[str] = (),
    max_length: int = 240,
) -> str:
    """Strip newlines, redact credentials/URL passwords, and bound message length."""
    cleaned = " ".join(str(raw_message).splitlines()).strip()
    cleaned = _URL_CREDENTIALS_RE.sub(r"\1:***@", cleaned)
    for secret in secrets:
        if secret and len(secret) >= 3:
            cleaned = cleaned.replace(secret, "***")
    if len(cleaned) > max_length:
        cleaned = f"{cleaned[: max_length - 3].rstrip()}..."
    return cleaned or "Unexpected service error."


def build_service_status(
    *,
    service: str,
    display_name: str,
    status: ServiceStatusEnum,
    configured: bool,
    available: bool,
    message: str,
    latency_ms: float | None = None,
    error: str | None = None,
    details: dict[str, Any] | None = None,
) -> ServiceStatusResponse:
    """Create a consistent ServiceStatusResponse object."""
    return ServiceStatusResponse(
        service=service,
        display_name=display_name,
        status=status,
        configured=configured,
        available=available,
        latency_ms=latency_ms,
        checked_at=utc_now_iso(),
        message=message,
        error=error,
        details=details or {},
    )
