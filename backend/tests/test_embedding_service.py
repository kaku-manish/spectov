"""Automated tests for SentenceTransformer embedding generation, validation, and failure handling."""

import math
from unittest.mock import MagicMock

import pytest

from backend.models.status import ServiceStatusEnum
from backend.services.embedding_service import EmbeddingService
from backend.utils.exceptions import ServiceUnavailableError


def test_real_minilm_embedding_generation_and_normalization() -> None:
    """Verify real 384-d CPU embeddings from sentence-transformers/all-MiniLM-L6-v2."""
    service = EmbeddingService(
        model_name="sentence-transformers/all-MiniLM-L6-v2",
        device="cpu",
        expected_dimension=384,
    )
    assert service.initialize() is True
    assert service.dimension == 384

    vec = service.embed_text("Server A uses Python 3.12 in production.")
    assert len(vec) == 384
    norm = math.sqrt(sum(v * v for v in vec))
    assert abs(norm - 1.0) < 1e-4

    batch = service.embed_batch(
        [
            "Server A runs Python version 3.10.",
            "The Python runtime of Server A has been upgraded to version 3.12.",
        ]
    )
    assert len(batch) == 2
    assert all(len(item) == 384 for item in batch)

    # Semantically related sentences must have substantial positive cosine similarity
    sim = sum(a * b for a, b in zip(batch[0], batch[1]))
    assert sim > 0.70

    status = service.check_connection()
    assert status.status == ServiceStatusEnum.CONNECTED
    assert status.details["dimension"] == 384


def test_embedding_validation_and_load_failure_never_returns_fake_vectors(
    monkeypatch,
) -> None:
    broken = EmbeddingService(model_name="nonexistent/fake-model", device="cpu")
    monkeypatch.setattr(
        broken,
        "_load_sentence_transformer",
        MagicMock(side_effect=RuntimeError("HuggingFace download failed")),
    )

    assert broken.initialize() is False
    status = broken.check_connection()
    assert status.status == ServiceStatusEnum.ERROR
    assert status.available is False

    with pytest.raises(ServiceUnavailableError):
        broken.embed_text("Server A uses Python 3.12.")

    with pytest.raises(ValueError):
        broken.embed_text("   ")
