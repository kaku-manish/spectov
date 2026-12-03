"""Pydantic schemas for health checks and service connectivity status."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ServiceStatusEnum(str, Enum):
    """Canonical connectivity states reported by backend health endpoints."""

    CONNECTED = "Connected"
    DISCONNECTED = "Disconnected"
    NOT_CONFIGURED = "Not Configured"
    ERROR = "Error"


class ServiceStatusResponse(BaseModel):
    """Standardized status payload for an individual MemoryMesh service."""

    service: str
    display_name: str
    status: ServiceStatusEnum
    configured: bool
    available: bool
    latency_ms: float | None = None
    checked_at: str
    message: str
    error: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class HealthResponse(BaseModel):
    """Response schema for GET /api/health."""

    status: str = "ok"
    app_name: str
    version: str
    environment: str
    phase: str
    backend_available: bool = True
    initialization_status: str = "initialized"
    timestamp: str


class SystemStatusResponse(BaseModel):
    """Aggregated status response for GET /api/status."""

    app_name: str
    version: str
    environment: str
    phase: str
    initialization_status: str
    checked_at: str
    overall_status: str
    services: dict[str, ServiceStatusResponse]
    embeddings: ServiceStatusResponse | None = None
