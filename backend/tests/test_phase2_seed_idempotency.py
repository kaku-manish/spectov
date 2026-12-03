"""Tests for synthetic dataset structure and seed script idempotency."""

import json
from pathlib import Path

from backend.database.chroma_db import ChromaDatabase
from backend.scripts.seed_database import DEFAULT_DATASET_PATH, seed_dataset
from backend.tests.in_memory_store import (
    FakeAuditService,
    FakeConflictRepository,
    FakeEntityRepository,
    FakeGraphRepository,
    FakeMemoryRepository,
    FakeSourceRepository,
    InMemoryGraphState,
)


def test_sample_dataset_contains_required_scenario() -> None:
    data = json.loads(DEFAULT_DATASET_PATH.read_text(encoding="utf-8"))
    assert data["synthetic"] is True
    assert 25 <= len(data["memories"]) <= 40

    mem_by_id = {m["memory_id"]: m for m in data["memories"]}
    assert mem_by_id["M001"]["value"] == "3.10"
    assert mem_by_id["M001"]["status"] == "historical"
    assert mem_by_id["M002"]["value"] == "3.12"
    assert mem_by_id["M002"]["status"] == "current"
    assert mem_by_id["M003"]["value"] == "3.11"
    assert mem_by_id["M003"]["status"] == "disputed"
    assert mem_by_id["M004"]["context"] == {"environment": "development"}

    deps = {(d["source_entity_id"], d["target_entity_id"]) for d in data["dependencies"]}
    assert ("ENT-APP-X", "ENT-SERVER-A") in deps
    assert ("ENT-SERVICE-Y", "ENT-SERVER-A") in deps

    sups = {(s["new_memory_id"], s["old_memory_id"]) for s in data["supersedes"]}
    assert ("M002", "M001") in sups

    confs = {(c["incoming_memory_id"], c["existing_memory_id"]) for c in data["conflicts"]}
    assert ("M003", "M002") in confs


def test_seed_script_is_idempotent_across_repeated_runs(
    monkeypatch, tmp_path: Path
) -> None:
    """Running seed_dataset twice creates records once and zero duplicates on rerun."""
    state = InMemoryGraphState()
    entity_repo = FakeEntityRepository(state)
    source_repo = FakeSourceRepository(state)
    memory_repo = FakeMemoryRepository(state)
    conflict_repo = FakeConflictRepository(state)
    graph_repo = FakeGraphRepository(state, memory_repo)
    audit = FakeAuditService(state)

    class _DummyNeo4j:
        is_configured = True

        def execute_read(self, fn):
            return fn(None)

        def execute_write(self, fn):
            return fn(None)

    monkeypatch.setattr("backend.scripts.seed_database.initialize_neo4j_schema", lambda *a, **kw: {"initialized": True})
    monkeypatch.setattr("backend.scripts.seed_database.EntityRepository", lambda db: entity_repo)
    monkeypatch.setattr("backend.scripts.seed_database.SourceRepository", lambda db: source_repo)
    monkeypatch.setattr("backend.scripts.seed_database.MemoryRepository", lambda db: memory_repo)
    monkeypatch.setattr("backend.scripts.seed_database.ConflictRepository", lambda db: conflict_repo)
    monkeypatch.setattr("backend.scripts.seed_database.GraphRepository", lambda db: graph_repo)
    monkeypatch.setattr("backend.scripts.seed_database.AuditService", lambda **kw: audit)

    def _fake_supersedes(db, *, new_memory_id, old_memory_id, reason, audit):
        pair = (new_memory_id, old_memory_id)
        if pair in state.supersedes:
            return False
        state.supersedes.append(pair)
        return True

    monkeypatch.setattr(
        "backend.scripts.seed_database._create_supersedes_edge_if_missing",
        _fake_supersedes,
    )

    chroma = ChromaDatabase(persist_directory=tmp_path / "seed_chroma")
    chroma.initialize()

    try:
        first = seed_dataset(neo4j_db=_DummyNeo4j(), chroma_db=chroma)  # type: ignore[arg-type]
        assert first["sources_created"] == 7
        assert first["entities_created"] == 10
        assert first["dependencies_created"] == 6
        assert first["memories_created"] == 30
        assert first["supersedes_created"] == 6
        assert first["conflicts_created"] == 2

        second = seed_dataset(neo4j_db=_DummyNeo4j(), chroma_db=chroma)  # type: ignore[arg-type]
        assert second == {
            "sources_created": 0,
            "entities_created": 0,
            "dependencies_created": 0,
            "memories_created": 0,
            "supersedes_created": 0,
            "conflicts_created": 0,
        }
        assert len(state.memories) == 30
    finally:
        chroma.close()
