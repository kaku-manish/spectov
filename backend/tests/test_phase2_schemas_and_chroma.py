"""Tests for Phase 2 schemas, temporal validation, normalization, and ChromaDB prep."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.database.chroma_db import ChromaDatabase, MEMORY_EMBEDDINGS_COLLECTION
from backend.models.context import build_context_identity, normalize_context_dict
from backend.models.entity import normalize_entity_name
from backend.models.memory import MemoryCreateRequest, MemoryUpdateRequest
from backend.models.source import SourceCategory, SourceCreateRequest
from backend.services.vector_index_service import VectorIndexService
from backend.tests.in_memory_store import FakeMemoryRepository, InMemoryGraphState


def test_entity_name_normalization_determinism() -> None:
    assert normalize_entity_name("Server A") == "server a"
    assert normalize_entity_name("server-a") == "server a"
    assert normalize_entity_name("SERVER   A") == "server a"
    assert normalize_entity_name("server_a") == "server a"
    assert normalize_entity_name("Server B") != normalize_entity_name("Server A")


def test_context_normalization_distinguishes_environments() -> None:
    prod_id, prod_name, _, prod_key = build_context_identity({"environment": "production"})
    dev_id, dev_name, _, dev_key = build_context_identity({"environment": "development"})
    assert prod_id != dev_id
    assert prod_name == "production"
    assert dev_name == "development"
    assert prod_key != dev_key

    # Key order independence
    ctx_a = build_context_identity({"department": "engineering", "environment": "production"})
    ctx_b = build_context_identity({"Environment": "production", "Department": "engineering"})
    assert ctx_a[0] == ctx_b[0]
    assert normalize_context_dict({" environment ": " production "}) == {"environment": "production"}


def test_invalid_temporal_ranges_rejected() -> None:
    # valid_until equal to valid_from -> rejected
    with pytest.raises(ValidationError):
        MemoryCreateRequest(
            entity="Server A",
            property="python_version",
            value="3.10",
            raw_text="Server A uses Python 3.10",
            source_id="SRC001",
            valid_from="2026-06-01",
            valid_until="2026-06-01",
        )

    # valid_until before valid_from -> rejected
    with pytest.raises(ValidationError):
        MemoryCreateRequest(
            entity="Server A",
            property="python_version",
            value="3.10",
            raw_text="Server A uses Python 3.10",
            source_id="SRC001",
            valid_from="2026-06-01",
            valid_until="2026-01-01",
        )


def test_confidence_defaults_to_none_and_source_verification_separate() -> None:
    mem = MemoryCreateRequest(
        entity="Server A",
        property="python_version",
        value="3.12",
        raw_text="Server A uses Python 3.12",
        source_id="SRC001",
    )
    assert mem.confidence is None

    src = SourceCreateRequest(
        source_name="External DB",
        source_type=SourceCategory.OFFICIAL_DATABASE,
        reliability_score=0.9,
    )
    # Selecting Official database category does not automatically verify the source.
    assert src.verified is False


def test_patch_schema_rejects_factual_and_temporal_fields() -> None:
    with pytest.raises(ValidationError):
        MemoryUpdateRequest(value="3.13")  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        MemoryUpdateRequest(valid_until="2027-01-01")  # type: ignore[call-arg]


def test_chromadb_collection_init_dimension_check_and_reconciliation(
    tmp_path: Path,
) -> None:
    chroma_dir = tmp_path / "chroma_phase2"
    chroma = ChromaDatabase(persist_directory=chroma_dir)
    chroma.initialize()

    stats = chroma.get_collection_stats()
    assert stats["available"] is True
    assert stats["collection_name"] == MEMORY_EMBEDDINGS_COLLECTION
    assert stats["record_count"] == 0
    assert stats["metadata"]["hnsw:space"] == "cosine"

    # Reject empty or mismatched vector dimensions without generating fake vectors
    with pytest.raises(ValueError):
        chroma.add_record(memory_id="M1", embedding=[], document="bad", metadata={})

    res = chroma.add_record(
        memory_id="M1",
        embedding=[0.1, 0.2, 0.3],
        document="Server A uses Python 3.12",
        metadata={"version": 1},
    )
    assert res["indexed"] is True
    assert res["dimension"] == 3

    with pytest.raises(ValueError):
        chroma.add_record(
            memory_id="M2",
            embedding=[0.1, 0.2],  # dimension mismatch
            document="Mismatched dimension",
            metadata={},
        )

    # Reconciliation against Neo4j repository state
    state = InMemoryGraphState()
    state.memories["M1"] = {
        "memory_id": "M1",
        "status": "current",
        "version": 2,  # newer than stored version=1 -> stale
        "recorded_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-06-01T00:00:00Z",
        "vector_status": "indexed",
    }
    state.memories["M2"] = {
        "memory_id": "M2",
        "status": "current",
        "version": 1,
        "recorded_at": "2026-01-01T00:00:00Z",
        "updated_at": None,
        "vector_status": "pending_index",
    }
    memory_repo = FakeMemoryRepository(state)
    vector_service = VectorIndexService(chroma)
    report = vector_service.reconcile(memory_repo)  # type: ignore[arg-type]

    assert report["pending_index_ids"] == ["M2"]
    assert report["stale_in_chroma_ids"] == ["M1"]
    assert report["orphaned_in_chroma_ids"] == []

    # Verify persistence across ChromaDB restart
    chroma.close()
    restarted = ChromaDatabase(persist_directory=chroma_dir)
    restarted.initialize()
    assert restarted.get_record("M1") is not None
    restarted.close()
