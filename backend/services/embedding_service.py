"""Thread-safe SentenceTransformer embedding service for semantic indexing and search."""

import math
import threading
import time
from typing import Any

from backend.models.status import ServiceStatusEnum, ServiceStatusResponse
from backend.utils.exceptions import ServiceUnavailableError
from backend.utils.logger import get_logger
from backend.utils.status_helpers import (
    build_service_status,
    elapsed_ms,
    sanitize_error_message,
)

logger = get_logger("embeddings")


def format_memory_embedding_text(
    *,
    entity: str | None,
    property_name: str | None,
    value: str | None,
    context: dict[str, Any] | None = None,
    raw_text: str | None = None,
) -> str:
    """Build consistent canonical text representation for indexing and similarity matching."""
    parts: list[str] = []
    if raw_text and raw_text.strip():
        parts.append(raw_text.strip())

    struct_bits: list[str] = []
    if entity and entity.strip():
        struct_bits.append(entity.strip())
    if property_name and property_name.strip():
        struct_bits.append(property_name.strip().replace("_", " "))
    if value is not None and str(value).strip():
        struct_bits.append(str(value).strip())
    if context:
        ctx_str = " ".join(f"{k} {v}" for k, v in sorted(context.items()))
        if ctx_str.strip():
            struct_bits.append(ctx_str.strip())

    if struct_bits:
        summary = " ".join(struct_bits)
        if not parts or summary.lower() not in parts[0].lower():
            parts.append(summary)

    return " — ".join(parts) if parts else ""


class EmbeddingService:
    """Generates normalized CPU text embeddings using a configurable SentenceTransformer model."""

    def __init__(
        self,
        *,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        device: str = "cpu",
        batch_size: int = 32,
        expected_dimension: int | None = 384,
    ) -> None:
        self._model_name = model_name.strip() or "sentence-transformers/all-MiniLM-L6-v2"
        self._device = device.strip() or "cpu"
        self._batch_size = max(1, int(batch_size))
        self._expected_dimension = expected_dimension
        self._model: Any | None = None
        self._dimension: int | None = expected_dimension
        self._init_error: str | None = None
        self._lock = threading.Lock()
        self._status: str = "not_loaded"

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def device(self) -> str:
        return self._device

    @property
    def dimension(self) -> int | None:
        return self._dimension

    @property
    def init_error(self) -> str | None:
        return self._init_error

    def _load_sentence_transformer(self) -> Any:
        from sentence_transformers import SentenceTransformer

        try:
            # Prefer locally cached weights first to avoid slow HuggingFace network retries.
            return SentenceTransformer(
                self._model_name,
                device=self._device,
                local_files_only=True,
            )
        except Exception:
            return SentenceTransformer(self._model_name, device=self._device)

    @property
    def is_loaded(self) -> bool:
        """Return True only when model weights are already loaded in memory."""
        return self._model is not None

    def initialize(self) -> bool:
        """Load the SentenceTransformer model once in a thread-safe manner."""
        with self._lock:
            if self._model is not None:
                return True
            try:
                model = self._load_sentence_transformer()
                dim_getter = getattr(model, "get_embedding_dimension", None) or getattr(
                    model, "get_sentence_embedding_dimension", None
                )
                if callable(dim_getter):
                    detected_dim = int(dim_getter())
                    if (
                        self._expected_dimension is not None
                        and detected_dim != self._expected_dimension
                    ):
                        raise ValueError(
                            f"Loaded embedding model dimension {detected_dim} != expected {self._expected_dimension}."
                        )
                    self._dimension = detected_dim

                self._model = model
                self._init_error = None
                self._status = "loaded"
                logger.info(
                    "Embedding model initialized",
                    extra={
                        "service": "embeddings",
                        "model": self._model_name,
                        "device": self._device,
                        "dimension": self._dimension,
                    },
                )
                return True
            except Exception as exc:
                self._model = None
                self._status = "error"
                self._init_error = sanitize_error_message(str(exc))
                logger.error(
                    "Failed to initialize embedding model",
                    extra={
                        "service": "embeddings",
                        "model": self._model_name,
                        "error": self._init_error,
                    },
                )
                return False

    def is_available(self) -> bool:
        """Return True if the model is loaded or initializes cleanly."""
        if self._model is not None:
            return True
        if self._status == "error":
            return False
        return self.initialize()

    def _validate_vector(self, vector: list[float]) -> list[float]:
        if not vector:
            raise ValueError("Embedding model returned an empty vector.")
        cleaned = [float(x) for x in vector]
        if any(not math.isfinite(x) for x in cleaned):
            raise ValueError("Embedding vector contains non-finite values.")
        if self._dimension is not None and len(cleaned) != self._dimension:
            raise ValueError(
                f"Embedding vector length {len(cleaned)} does not match expected dimension {self._dimension}."
            )
        return cleaned

    def embed_text(self, text: str) -> list[float]:
        """Generate a normalized embedding vector for a single text string."""
        cleaned_text = text.strip()
        if not cleaned_text:
            raise ValueError("Cannot generate embedding for empty text.")
        return self.embed_batch([cleaned_text])[0]

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Generate normalized embedding vectors for a batch of texts."""
        if not texts:
            return []
        cleaned_texts = [t.strip() for t in texts]
        if any(not t for t in cleaned_texts):
            raise ValueError("All texts in embedding batch must be non-empty.")

        if self._model is None and not self.initialize():
            raise ServiceUnavailableError(
                f"Embedding model '{self._model_name}' is unavailable: {self._init_error or 'failed to load'}."
            )

        with self._lock:
            raw_vectors = self._model.encode(  # type: ignore[union-attr]
                cleaned_texts,
                batch_size=self._batch_size,
                normalize_embeddings=True,
                show_progress_bar=False,
            )

        results: list[list[float]] = []
        for vec in raw_vectors:
            as_list = vec.tolist() if hasattr(vec, "tolist") else list(vec)
            results.append(self._validate_vector(as_list))
        return results

    def get_status(self) -> dict[str, Any]:
        """Return diagnostic metadata for the configured embedding model."""
        return {
            "model_name": self._model_name,
            "device": self._device,
            "batch_size": self._batch_size,
            "dimension": self._dimension,
            "loaded": self._model is not None,
            "available": self._model is not None,
            "status": self._status,
            "error": self._init_error,
        }

    def check_connection(self) -> ServiceStatusResponse:
        """Verify embedding model availability and dimension without generating fake vectors."""
        start = time.perf_counter()
        if self._model is None:
            self.initialize()

        if self._model is None:
            return build_service_status(
                service="embeddings",
                display_name="Embedding Model",
                status=ServiceStatusEnum.ERROR,
                configured=True,
                available=False,
                latency_ms=elapsed_ms(start),
                message=f"Embedding model '{self._model_name}' failed to load.",
                error=self._init_error or "SentenceTransformer initialization failed.",
                details={
                    "model": self._model_name,
                    "device": self._device,
                    "dimension": self._dimension,
                },
            )

        return build_service_status(
            service="embeddings",
            display_name="Embedding Model",
            status=ServiceStatusEnum.CONNECTED,
            configured=True,
            available=True,
            latency_ms=elapsed_ms(start),
            message=f"Loaded {self._model_name} on {self._device}.",
            details={
                "model": self._model_name,
                "device": self._device,
                "dimension": self._dimension,
            },
        )
