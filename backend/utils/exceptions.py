"""Centralized exception types and FastAPI error handlers."""

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend.utils.logger import get_logger

logger = get_logger("errors")


class ConfigurationError(Exception):
    """Raised when required application configuration is invalid."""


class DomainError(Exception):
    """Base domain exception mapped to a specific HTTP status code."""

    status_code: int = 400
    error_label: str = "Domain error"

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        if status_code is not None:
            self.status_code = status_code
        self.message = message


class NotFoundError(DomainError):
    """Raised when a requested memory, entity, source, or conflict does not exist."""

    status_code = 404
    error_label = "Resource not found"


class DuplicateResourceError(DomainError):
    """Raised when creating a record with an already-existing primary identifier."""

    status_code = 409
    error_label = "Duplicate resource"


class ValidationDomainError(DomainError):
    """Raised when domain invariants (temporal bounds, cycles, immutable fields) fail."""

    status_code = 422
    error_label = "Domain validation error"


class ServiceUnavailableError(DomainError):
    """Raised when Neo4j or another required backend dependency is unavailable."""

    status_code = 503
    error_label = "Service unavailable"


def register_exception_handlers(app: FastAPI) -> None:
    """Attach standardized JSON exception handlers to the FastAPI application."""

    @app.exception_handler(DomainError)
    async def domain_exception_handler(request: Request, exc: DomainError) -> JSONResponse:
        logger.warning(
            "Domain exception raised",
            extra={
                "path": str(request.url.path),
                "status_code": exc.status_code,
                "error": exc.error_label,
            },
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": exc.error_label,
                "detail": exc.message,
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        logger.warning(
            "Request validation failed",
            extra={"path": str(request.url.path), "errors": len(exc.errors())},
        )
        return JSONResponse(
            status_code=422,
            content={
                "error": "Validation error",
                "detail": jsonable_encoder(exc.errors()),
            },
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        logger.warning(
            "HTTP exception raised",
            extra={"path": str(request.url.path), "status_code": exc.status_code},
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": "Request error",
                "detail": exc.detail,
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "Unhandled server exception",
            extra={"path": str(request.url.path), "error_type": type(exc).__name__},
        )
        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal server error",
                "detail": "An unexpected internal error occurred.",
            },
        )
