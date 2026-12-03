"""Google Gemini API service wrapper using the official google-genai SDK."""

import random
import re
import threading
import time

import httpx
try:
    import httpx2

    _NETWORK_ERRORS: tuple[type[BaseException], ...] = (
        httpx.HTTPError,
        httpx2.HTTPError,
        TimeoutError,
        OSError,
        ConnectionError,
    )
except ImportError:  # pragma: no cover - optional internal transport dependency
    _NETWORK_ERRORS = (httpx.HTTPError, TimeoutError, OSError, ConnectionError)

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from backend.models.status import ServiceStatusEnum, ServiceStatusResponse
from backend.utils.exceptions import ServiceUnavailableError, ValidationDomainError
from backend.utils.logger import get_logger
from backend.utils.status_helpers import (
    build_service_status,
    elapsed_ms,
    sanitize_error_message,
)

logger = get_logger("gemini")

_RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({408, 429, 500, 502, 503, 504})
_RETRY_HINT_RE = re.compile(r"retry(?:\s+in|\s+after)?\s*[:=]?\s*(\d+(?:\.\d+)?)\s*s?", re.IGNORECASE)


def _extract_retry_delay_seconds(exc: Exception) -> float | None:
    """Parse bounded server-provided retry delay from response headers or API error text."""
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None) if response is not None else None
    if headers:
        raw_header = headers.get("retry-after") or headers.get("Retry-After")
        if raw_header:
            try:
                return max(0.2, min(float(raw_header), 8.0))
            except (TypeError, ValueError):
                pass
    message = str(getattr(exc, "message", "") or exc)
    match = _RETRY_HINT_RE.search(message)
    if match:
        try:
            return max(0.2, min(float(match.group(1)), 8.0))
        except ValueError:
            pass
    return None


def _compute_backoff_seconds(
    attempt: int,
    *,
    retry_hint: float | None = None,
    base: float = 0.5,
    cap: float = 6.0,
) -> float:
    if retry_hint is not None:
        return min(cap, retry_hint + random.uniform(0.05, 0.25))
    exp_delay = min(cap, base * (2 ** attempt))
    return exp_delay + random.uniform(0.05, 0.25)


class GeminiService:
    """Encapsulates Google Gemini client initialization, health verification, and structured extraction."""

    def __init__(
        self,
        api_key: str | None,
        model_name: str = "gemini-3.5-flash-lite",
        health_cache_ttl_seconds: float = 60.0,
    ) -> None:
        self._api_key = api_key.strip() if api_key and api_key.strip() else None
        self._model_name = (
            model_name.strip() if model_name and model_name.strip() else "gemini-3.5-flash-lite"
        )
        self._client: genai.Client | None = None
        self._init_error: str | None = None
        self._health_cache_ttl = max(0.0, float(health_cache_ttl_seconds))
        self._health_lock = threading.Lock()
        self._cached_health: ServiceStatusResponse | None = None
        self._cached_health_monotonic: float = 0.0

    def invalidate_health_cache(self) -> None:
        """Clear any cached connectivity result so the next check executes live."""
        with self._health_lock:
            self._cached_health = None
            self._cached_health_monotonic = 0.0

    @property
    def is_configured(self) -> bool:
        """Return True if a Gemini API key has been provided."""
        return self._api_key is not None

    @property
    def model_name(self) -> str:
        """Return configured Gemini model identifier."""
        return self._model_name

    def initialize(self) -> None:
        """Create the google-genai client when an API key is configured."""
        if not self.is_configured:
            logger.info("Gemini API key not provided; skipping client initialization")
            return

        try:
            self._client = genai.Client(api_key=self._api_key)
            self._init_error = None
            logger.info(
                "Gemini client initialized",
                extra={"service": "gemini", "model": self._model_name},
            )
        except Exception as exc:
            self._client = None
            self._init_error = sanitize_error_message(
                str(exc),
                secrets=[self._api_key] if self._api_key else (),
            )
            logger.error(
                "Failed to initialize Gemini client",
                extra={"service": "gemini", "error": self._init_error},
            )

    def _get_or_create_client(self) -> genai.Client:
        if self._client is None:
            self.initialize()
        if self._client is None:
            raise RuntimeError(self._init_error or "Gemini client failed to initialize.")
        return self._client

    def _perform_connectivity_ping(self) -> str | None:
        """Execute a minimal content-generation call to validate key, model, and quota."""
        client = self._get_or_create_client()
        response = client.models.generate_content(
            model=self._model_name,
            contents="Reply with OK.",
            config=types.GenerateContentConfig(
                max_output_tokens=4,
                temperature=0.0,
            ),
        )
        return getattr(response, "text", None)

    def _invoke_structured_generation(
        self,
        *,
        system_instruction: str,
        user_content: str,
    ) -> str:
        """Execute structured JSON extraction request against Gemini."""
        client = self._get_or_create_client()
        response = client.models.generate_content(
            model=self._model_name,
            contents=user_content,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                temperature=0.0,
            ),
        )
        text = getattr(response, "text", None)
        if not text or not str(text).strip():
            raise ValidationDomainError("Gemini returned an empty extraction response.")
        return str(text)

    def extract_structured_json(
        self,
        *,
        system_instruction: str,
        user_content: str,
        max_retries: int = 2,
    ) -> str:
        """Call Gemini for structured extraction with bounded retries and sanitized errors."""
        if not self.is_configured:
            raise ServiceUnavailableError(
                "Gemini API key is not configured. Configure GEMINI_API_KEY in backend/.env or use Manual Entry."
            )

        secrets = [self._api_key] if self._api_key else ()
        attempt = 0
        while True:
            try:
                return self._invoke_structured_generation(
                    system_instruction=system_instruction,
                    user_content=user_content,
                )
            except genai_errors.APIError as exc:
                status, _, error_msg = self._classify_api_error(exc)
                code = getattr(exc, "code", None)
                is_retryable = code in _RETRYABLE_STATUS_CODES
                if is_retryable and attempt < max_retries:
                    delay = _compute_backoff_seconds(
                        attempt,
                        retry_hint=_extract_retry_delay_seconds(exc),
                        base=0.6,
                    )
                    attempt += 1
                    logger.info(
                        "Retrying Gemini extraction after transient API error",
                        extra={"service": "gemini", "code": code, "attempt": attempt, "delay_s": round(delay, 2)},
                    )
                    time.sleep(delay)
                    continue
                logger.warning(
                    "Gemini structured extraction API failure",
                    extra={"service": "gemini", "status": status.value, "attempts": attempt + 1, "error": error_msg},
                )
                raise ServiceUnavailableError(error_msg) from exc
            except _NETWORK_ERRORS as exc:
                if attempt < max_retries:
                    delay = _compute_backoff_seconds(attempt, base=0.5)
                    attempt += 1
                    logger.info(
                        "Retrying Gemini extraction after network error",
                        extra={"service": "gemini", "attempt": attempt, "delay_s": round(delay, 2)},
                    )
                    time.sleep(delay)
                    continue
                error_msg = sanitize_error_message(str(exc), secrets=secrets)
                logger.warning(
                    "Gemini extraction network failure",
                    extra={"service": "gemini", "attempts": attempt + 1, "error": error_msg},
                )
                raise ServiceUnavailableError(
                    f"Unable to reach Gemini API for extraction: {error_msg}"
                ) from exc
            except ValidationDomainError:
                raise
            except Exception as exc:
                error_msg = sanitize_error_message(str(exc), secrets=secrets)
                logger.error(
                    "Unexpected Gemini extraction error",
                    extra={"service": "gemini", "error": error_msg},
                )
                raise ServiceUnavailableError(
                    f"Gemini extraction failed: {error_msg}"
                ) from exc

    def _classify_api_error(
        self,
        exc: genai_errors.APIError,
    ) -> tuple[ServiceStatusEnum, str, str]:
        """Map google-genai APIError codes and messages to safe user-facing diagnostics."""
        status_code = getattr(exc, "code", None)
        raw_message = sanitize_error_message(
            getattr(exc, "message", "") or str(exc),
            secrets=[self._api_key] if self._api_key else (),
        )
        lowered = raw_message.lower()

        if (
            status_code in (401, 403)
            or "api key" in lowered
            or "permission" in lowered
            or "unauthenticated" in lowered
        ):
            return (
                ServiceStatusEnum.ERROR,
                "Gemini API authentication failed.",
                "Invalid Gemini API key or insufficient permissions.",
            )

        if (
            status_code == 429
            or "quota" in lowered
            or "rate limit" in lowered
            or "resource_exhausted" in lowered
        ):
            return (
                ServiceStatusEnum.ERROR,
                "Gemini API quota or rate limit exceeded.",
                "Gemini API quota exceeded or rate limit reached. Please retry later.",
            )

        if status_code == 404 or (
            "model" in lowered and ("not found" in lowered or "unsupported" in lowered)
        ):
            return (
                ServiceStatusEnum.ERROR,
                "Configured Gemini model is unavailable.",
                f"Gemini model '{self._model_name}' was not found or is not accessible.",
            )

        if status_code in (408, 500, 502, 503, 504):
            return (
                ServiceStatusEnum.DISCONNECTED,
                "Gemini API service is temporarily unavailable.",
                f"Gemini service returned HTTP {status_code}.",
            )

        return (
            ServiceStatusEnum.ERROR,
            "Gemini API request failed.",
            raw_message,
        )

    def check_connection(self) -> ServiceStatusResponse:
        """Verify live Gemini connectivity without exposing API credentials."""
        if not self.is_configured:
            return build_service_status(
                service="gemini",
                display_name="Gemini AI",
                status=ServiceStatusEnum.NOT_CONFIGURED,
                configured=False,
                available=False,
                message="Gemini API key is not configured.",
                error="Set GEMINI_API_KEY in backend/.env to enable Gemini connectivity.",
                details={"model": self._model_name},
            )

        with self._health_lock:
            if (
                self._cached_health is not None
                and self._health_cache_ttl > 0
                and (time.monotonic() - self._cached_health_monotonic) < self._health_cache_ttl
            ):
                cached_details = {**self._cached_health.details, "cached": True}
                return self._cached_health.model_copy(update={"details": cached_details})

        start = time.perf_counter()
        secrets = [self._api_key] if self._api_key else ()
        max_retries = 2

        for attempt in range(max_retries + 1):
            try:
                self._perform_connectivity_ping()
                latency = elapsed_ms(start)
                logger.info(
                    "Gemini connectivity check succeeded",
                    extra={
                        "service": "gemini",
                        "model": self._model_name,
                        "latency_ms": latency,
                        "attempts": attempt + 1,
                    },
                )
                resp = build_service_status(
                    service="gemini",
                    display_name="Gemini AI",
                    status=ServiceStatusEnum.CONNECTED,
                    configured=True,
                    available=True,
                    latency_ms=latency,
                    message=f"Connected to Gemini ({self._model_name}).",
                    details={"model": self._model_name, "cached": False, "attempts": attempt + 1},
                )
                with self._health_lock:
                    self._cached_health = resp
                    self._cached_health_monotonic = time.monotonic()
                return resp
            except genai_errors.APIError as exc:
                code = getattr(exc, "code", None)
                if code in _RETRYABLE_STATUS_CODES and attempt < max_retries:
                    delay = _compute_backoff_seconds(
                        attempt,
                        retry_hint=_extract_retry_delay_seconds(exc),
                        base=0.35,
                        cap=4.0,
                    )
                    time.sleep(delay)
                    continue
                latency = elapsed_ms(start)
                status, message, error_msg = self._classify_api_error(exc)
                logger.warning(
                    "Gemini API error during health check",
                    extra={
                        "service": "gemini",
                        "status": status.value,
                        "attempts": attempt + 1,
                        "latency_ms": latency,
                        "error": error_msg,
                    },
                )
                resp = build_service_status(
                    service="gemini",
                    display_name="Gemini AI",
                    status=status,
                    configured=True,
                    available=False,
                    latency_ms=latency,
                    message=message,
                    error=error_msg,
                    details={"model": self._model_name, "cached": False, "attempts": attempt + 1},
                )
                # Cache deterministic configuration/auth failures briefly to protect quota; never cache 503 outage.
                if code in (401, 403, 404):
                    with self._health_lock:
                        self._cached_health = resp
                        self._cached_health_monotonic = time.monotonic()
                return resp
            except _NETWORK_ERRORS as exc:
                if attempt == 0:
                    time.sleep(0.25)
                    continue
                latency = elapsed_ms(start)
                error_msg = sanitize_error_message(str(exc), secrets=secrets)
                logger.warning(
                    "Gemini network failure during health check",
                    extra={"service": "gemini", "attempts": attempt + 1, "error": error_msg},
                )
                return build_service_status(
                    service="gemini",
                    display_name="Gemini AI",
                    status=ServiceStatusEnum.DISCONNECTED,
                    configured=True,
                    available=False,
                    latency_ms=latency,
                    message="Unable to reach Gemini API.",
                    error=f"Network or timeout error while contacting Gemini API: {error_msg}",
                    details={"model": self._model_name, "cached": False, "attempts": attempt + 1},
                )
            except Exception as exc:
                latency = elapsed_ms(start)
                error_msg = sanitize_error_message(str(exc), secrets=secrets)
                logger.error(
                    "Unexpected error during Gemini health check",
                    extra={"service": "gemini", "attempts": attempt + 1, "error": error_msg},
                )
                return build_service_status(
                    service="gemini",
                    display_name="Gemini AI",
                    status=ServiceStatusEnum.ERROR,
                    configured=True,
                    available=False,
                    latency_ms=latency,
                    message="Gemini connectivity check failed.",
                    error=error_msg,
                    details={"model": self._model_name, "cached": False, "attempts": attempt + 1},
                )
