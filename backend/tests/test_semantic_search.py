"""Automated tests for ChromaDB semantic indexing, backfill, reconciliation, and search."""

from pathlib import Path
from unittest.mock import MagicMock

from backend.database.chroma_db import ChromaDatabase
from backend.models.semantic_search import (
    MatchClassification,
    RelatedSearchRequest,
    SemanticSearchRequest,
)
from backend.services.embedding_service import EmbeddingService
from backend.services.semantic_search_service import SemanticSearchService
from backend.services.vector_index_service import VectorIndexService
from backend.tests.in_memory_store import (
    FakeMemoryRepository,
    InMemoryGraphState,
)


def _seed_in_memory_records(state: InMemoryGraphState) -> None:
    state.sources["SRC001"] = {
        "source_id": "SRC001",
        "source_name": "CMDB Registry",
        "source_type": "Official database",
        "reliability_score": 0.98,
        "verified": True,
        "description": None,
        "created_at": "2026-01-01T00:00:00Z",
    }
    state.entities["ENT-SERVER-A"] = {
        "entity_id": "ENT-SERVER-A",
        "canonical_name": "Server A",
        "normalized_name": "server a",
        "entity_type": "infrastructure",
        "aliases": ["server-a"],
        "normalized_aliases": ["server a"],
        "description": None,
        "created_at": "2026-01-01T00:00:00Z",
    }
    state.entities["ENT-ALICE"] = {
        "entity_id": "ENT-ALICE",
        "canonical_name": "Alice Chen",
        "normalized_name": "alice chen",
        "entity_type": "person",
        "aliases": [],
        "normalized_aliases": [],
        "description": None,
        "created_at": "2026-01-01T00:00:00Z",
    }
    state.contexts["CTX-PROD"] = {
        "context_id": "CTX-PROD",
        "context_name": "production",
        "context_type": "environment",
        "normalized_key": "environment=production",
        "context_json": '{"environment": "production"}',
        "description": None,
    }
    state.contexts["CTX-DEV"] = {
        "context_id": "CTX-DEV",
        "context_name": "development",
        "context_type": "environment",
        "normalized_key": "environment=development",
        "context_json": '{"environment": "development"}',
        "description": None,
    }
    state.memories["M001"] = {
        "memory_id": "M001",
        "entity_id": "ENT-SERVER-A",
        "source_id": "SRC001",
        "context_id": "CTX-PROD",
        "property": "python_version",
        "value": "3.10",
        "data_type": "string",
        "raw_text": "Server A runs Python version 3.10 in production.",
        "confidence": None,
        "status": "current",
        "valid_from": "2026-01-01",
        "valid_until": None,
        "recorded_at": "2026-01-01T00:00:00Z",
        "updated_at": None,
        "version": 1,
        "tags": ["python"],
        "metadata_json": "{}",
        "vector_status": "pending_index",
    }
    state.memories["M004"] = {
        "memory_id": "M004",
        "entity_id": "ENT-SERVER-A",
        "source_id": "SRC001",
        "context_id": "CTX-DEV",
        "property": "python_version",
        "value": "3.11",
        "data_type": "string",
        "raw_text": "Server A uses Python 3.11 in development.",
        "confidence": None,
        "status": "current",
        "valid_from": "2026-03-01",
        "valid_until": None,
        "recorded_at": "2026-03-01T00:00:00Z",
        "updated_at": None,
        "version": 1,
        "tags": ["python"],
        "metadata_json": "{}",
        "vector_status": "pending_index",
    }
    state.memories["M024"] = {
        "memory_id": "M024",
        "entity_id": "ENT-ALICE",
        "source_id": "SRC001",
        "context_id": "CTX-PROD",
        "property": "employee_role",
        "value": "Staff Platform Architect",
        "data_type": "string",
        "raw_text": "Alice Chen serves as Staff Platform Architect.",
        "confidence": None,
        "status": "current",
        "valid_from": "2026-04-01",
        "valid_until": None,
        "recorded_at": "2026-04-01T00:00:00Z",
        "updated_at": None,
        "version": 1,
        "tags": ["role"],
        "metadata_json": "{}",
        "vector_status": "pending_index",
    }


def test_backfill_semantic_search_recall_and_related_matching(tmp_path: Path) -> None:
    state = InMemoryGraphState()
    _seed_in_memory_records(state)
    memory_repo = FakeMemoryRepository(state)

    chroma = ChromaDatabase(persist_directory=tmp_path / "chroma_semantic")
    chroma.initialize()
    embeddings = EmbeddingService()
    assert embeddings.initialize() is True

    vector_service = VectorIndexService(chroma, embeddings)

    # 1. Initial reconciliation shows 3 pending_index records
    initial_rec = vector_service.reconcile(memory_repo)  # type: ignore[arg-type]
    assert initial_rec["pending_index_count"] == 3
    assert initial_rec["indexed_count"] == 0

    # 2. Backfill indexes all 3 memories with real 384-d embeddings
    backfill_res = vector_service.backfill_pending_memories(memory_repo)  # type: ignore[arg-type]
    assert backfill_res["success"] is True
    assert backfill_res["indexed"] == 3
    assert state.memories["M001"]["vector_status"] == "indexed"

    # Re-running backfill is idempotent (0 processed, no duplicates)
    second_backfill = vector_service.backfill_pending_memories(memory_repo)  # type: ignore[arg-type]
    assert second_backfill["processed"] == 0

    # 3. Semantic query matches software runtime memories
    search_service = SemanticSearchService(
        chroma_db=chroma,
        memory_repo=memory_repo,  # type: ignore[arg-type]
        embedding_service=embeddings,
        default_top_k=5,
        related_threshold=0.55,
        strong_threshold=0.80,
    )
    sem_res = search_service.search_semantic(
        SemanticSearchRequest(query="What software runtime is Server A using?", top_k=3)
    )
    assert len(sem_res.results) >= 1
    top_ids = [r.memory.memory_id for r in sem_res.results]
    assert "M001" in top_ids or "M004" in top_ids
    assert all(0.0 <= r.semantic_similarity <= 1.0 for r in sem_res.results)

    # 4. Related memory comparison distinguishes same-context differing value vs different context
    rel_res = search_service.find_related_memories(
        RelatedSearchRequest(
            entity="Server A",
            entity_id="ENT-SERVER-A",
            property="python_version",
            value="3.12",
            context={"environment": "production"},
            raw_text="The Python runtime of Server A has been upgraded to version 3.12 in production.",
        )
    )
    by_id = {c.existing_memory_id: c for c in rel_res.candidates}
    assert "M001" in by_id
    assert by_id["M001"].same_entity is True
    assert by_id["M001"].same_property is True
    assert by_id["M001"].context_match is True
    assert by_id["M001"].value_match is False
    assert by_id["M001"].classification == MatchClassification.DIFFERING_VALUE_CANDIDATE
    assert by_id["M001"].semantic_similarity > 0.65

    assert "M004" in by_id
    assert by_id["M004"].context_match is False
    assert by_id["M004"].classification == MatchClassification.DIFFERENT_CONTEXT_CANDIDATE

    chroma.close()


def test_indexing_failure_preserves_neo4j_memory_and_marks_index_failed(
    tmp_path: Path, monkeypatch
) -> None:
    state = InMemoryGraphState()
    _seed_in_memory_records(state)
    memory_repo = FakeMemoryRepository(state)

    chroma = ChromaDatabase(persist_directory=tmp_path / "chroma_fail")
    chroma.initialize()
    broken_embeddings = EmbeddingService()
    monkeypatch.setattr(broken_embeddings, "is_available", lambda: False)

    vector_service = VectorIndexService(chroma, broken_embeddings)
    res = vector_service.index_memory_record(
        memory_repo.get_by_id("M001"),  # type: ignore[arg-type]
        memory_repo=memory_repo,  # type: ignore[arg-type]
    )

    assert res["indexed"] is False
    assert state.memories["M001"]["vector_status"] == "index_failed"
    assert memory_repo.get_by_id("M001") is not None  # Neo4j authoritative memory intact!
    chroma.close()


def test_recall_at_5_on_synthetic_nl_scenarios(tmp_path: Path) -> None:
    """Measure genuine Recall@5 over sample_memories.json nl_test_scenarios using real embeddings."""
    import json
    from backend.scripts.seed_database import DEFAULT_DATASET_PATH
    from backend.tests.in_memory_store import FakeEntityRepository, FakeSourceRepository

    dataset = json.loads(DEFAULT_DATASET_PATH.read_text(encoding="utf-8"))
    state = InMemoryGraphState()
    entity_repo = FakeEntityRepository(state)
    source_repo = FakeSourceRepository(state)
    memory_repo = FakeMemoryRepository(state)

    for src in dataset["sources"]:
        source_repo.create(
            source_id=src["source_id"],
            source_name=src["source_name"],
            source_type=src["source_type"],
            reliability_score=src.get("reliability_score"),
            verified=bool(src.get("verified", False)),
            description=src.get("description"),
            created_at="2026-01-01T00:00:00Z",
        )
    for ent in dataset["entities"]:
        entity_repo.create(
            entity_id=ent["entity_id"],
            canonical_name=ent["canonical_name"],
            normalized_name=ent["canonical_name"].lower(),
            entity_type=ent.get("entity_type", "concept"),
            aliases=ent.get("aliases", []),
            normalized_aliases=[a.lower() for a in ent.get("aliases", [])],
            description=ent.get("description"),
            created_at="2026-01-01T00:00:00Z",
        )
    for mem in dataset["memories"]:
        ctx_dict = mem.get("context", {})
        ctx_id = f"CTX-{hash(json.dumps(ctx_dict, sort_keys=True)) & 0xFFFFFF:06X}"
        memory_repo.create(
            {
                "memory_id": mem["memory_id"],
                "entity_id": mem["entity_id"],
                "source_id": mem["source_id"],
                "context_id": ctx_id,
                "context_name": next(iter(ctx_dict.values()), "global") if ctx_dict else "global",
                "context_type": "environment" if "environment" in ctx_dict else "global",
                "normalized_key": json.dumps(ctx_dict, sort_keys=True),
                "context_json": json.dumps(ctx_dict, sort_keys=True),
                "context_description": "seed",
                "property": mem["property"],
                "value": mem["value"],
                "data_type": mem.get("data_type", "string"),
                "raw_text": mem["raw_text"],
                "confidence": None,
                "status": mem.get("status", "current"),
                "valid_from": mem.get("valid_from"),
                "valid_until": mem.get("valid_until"),
                "recorded_at": "2026-01-01T00:00:00Z",
                "updated_at": None,
                "version": mem.get("version", 1),
                "tags": mem.get("tags", []),
                "metadata_json": "{}",
                "vector_status": "pending_index",
                "event_id": f"EVT-{mem['memory_id']}",
                "event_action": "CREATED",
                "event_reason": "dataset",
                "new_state_json": "{}",
            }
        )

    chroma = ChromaDatabase(persist_directory=tmp_path / "chroma_eval")
    chroma.initialize()
    embeddings = EmbeddingService()
    assert embeddings.initialize() is True

    vector_service = VectorIndexService(chroma, embeddings)
    backfill = vector_service.backfill_pending_memories(memory_repo)  # type: ignore[arg-type]
    non_archived = sum(
        1 for m in dataset["memories"] if m.get("status") != "archived"
    )
    assert backfill["indexed"] == non_archived

    search_service = SemanticSearchService(
        chroma_db=chroma,
        memory_repo=memory_repo,  # type: ignore[arg-type]
        embedding_service=embeddings,
        default_top_k=5,
        related_threshold=0.45,
    )

    scenarios = [
        s
        for s in dataset.get("nl_test_scenarios", [])
        if s.get("expected_related_memory_ids")
    ]
    assert len(scenarios) >= 20

    hits = 0
    for sc in scenarios:
        res = search_service.search_semantic(
            SemanticSearchRequest(query=sc["statement"], top_k=5)
        )
        retrieved_ids = {r.memory.memory_id for r in res.results}
        expected_ids = set(sc["expected_related_memory_ids"])
        if retrieved_ids & expected_ids:
            hits += 1

    recall_at_5 = hits / len(scenarios)
    print(f"Recall@5={recall_at_5:.4f} ({hits}/{len(scenarios)})")
    assert recall_at_5 >= 0.85
    chroma.close()
