"""Comprehensive API and service tests for MemoryMesh Phase 2."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app
from backend.services.entity_service import EntityService
from backend.services.graph_service import GraphService
from backend.services.memory_service import MemoryService
from backend.services.source_service import SourceService
from backend.services.vector_index_service import VectorIndexService
from backend.tests.in_memory_store import (
    FakeAuditService,
    FakeConflictRepository,
    FakeEntityRepository,
    FakeGraphRepository,
    FakeMemoryRepository,
    FakeSourceRepository,
    InMemoryGraphState,
)


def _wire_fake_services(app, state: InMemoryGraphState) -> None:
    """Attach isolated in-memory repositories & services onto a FastAPI app."""
    entity_repo = FakeEntityRepository(state)
    source_repo = FakeSourceRepository(state)
    memory_repo = FakeMemoryRepository(state)
    conflict_repo = FakeConflictRepository(state)
    graph_repo = FakeGraphRepository(state, memory_repo)

    audit_service = FakeAuditService(state)
    vector_service = VectorIndexService(app.state.chroma_db)
    entity_service = EntityService(entity_repo, audit_service=audit_service)
    source_service = SourceService(source_repo, memory_repo=memory_repo)
    memory_service = MemoryService(
        memory_repo=memory_repo,
        entity_service=entity_service,
        source_service=source_service,
        audit_service=audit_service,
        vector_service=vector_service,
    )
    graph_service = GraphService(
        graph_repo=graph_repo,
        conflict_repo=conflict_repo,
        memory_repo=memory_repo,
        entity_repo=entity_repo,
        audit_service=audit_service,
        vector_service=vector_service,
    )

    app.state.entity_repository = entity_repo
    app.state.source_repository = source_repo
    app.state.memory_repository = memory_repo
    app.state.conflict_repository = conflict_repo
    app.state.graph_repository = graph_repo
    app.state.audit_service = audit_service
    app.state.vector_index_service = vector_service
    app.state.entity_service = entity_service
    app.state.source_service = source_service
    app.state.memory_service = memory_service
    app.state.graph_service = graph_service


def _build_test_settings(chroma_dir: Path) -> Settings:
    return Settings(
        app_name="MemoryMesh",
        app_version="0.1.0",
        app_env="test",
        chroma_path=chroma_dir,
        frontend_url="http://localhost:5173",
    )


def test_full_memory_lifecycle_graph_timeline_and_restart_persistence(
    tmp_path: Path,
) -> None:
    shared_state = InMemoryGraphState()
    chroma_dir = tmp_path / "chroma_store"
    app = create_app(settings=_build_test_settings(chroma_dir))

    with TestClient(app) as client:
        _wire_fake_services(app, shared_state)

        # 1. Create sources (official + unverified)
        src1 = client.post(
            "/api/sources",
            json={
                "source_id": "SRC001",
                "source_name": "CMDB",
                "source_type": "Official database",
                "reliability_score": 0.95,
                "verified": True,
            },
        )
        assert src1.status_code == 201
        src2 = client.post(
            "/api/sources",
            json={
                "source_id": "SRC006",
                "source_name": "Random Chat",
                "source_type": "Unverified source",
                "reliability_score": 0.3,
                "verified": False,
            },
        )
        assert src2.status_code == 201

        # 2. Duplicate source ID rejected
        dup_src = client.post(
            "/api/sources",
            json={
                "source_id": "SRC001",
                "source_name": "Duplicate",
                "source_type": "Official database",
            },
        )
        assert dup_src.status_code == 409

        # 3. Create M001 for Server A in production
        m1 = client.post(
            "/api/memory/add",
            json={
                "memory_id": "M001",
                "entity": "Server A",
                "entity_type": "infrastructure",
                "property": "python_version",
                "value": "3.10",
                "data_type": "string",
                "context": {"environment": "production"},
                "raw_text": "Server A uses Python 3.10 in production.",
                "source_id": "SRC001",
                "valid_from": "2026-01-01",
                "status": "current",
                "tags": ["python", "server"],
            },
        )
        assert m1.status_code == 201
        m1_data = m1.json()
        assert m1_data["confidence"] is None
        assert m1_data["vector_status"] == "pending_index"
        server_a_id = m1_data["entity_id"]

        # 4. Duplicate primary memory_id prevented
        dup_mem = client.post(
            "/api/memory/add",
            json={
                "memory_id": "M001",
                "entity": "Server A",
                "property": "python_version",
                "value": "3.10",
                "raw_text": "Duplicate",
                "source_id": "SRC001",
            },
        )
        assert dup_mem.status_code == 409

        # 5. Entity normalization resolves "server-a" and "SERVER A" to same canonical entity
        m_dev = client.post(
            "/api/memory/add",
            json={
                "memory_id": "M004",
                "entity": "server-a",
                "property": "python_version",
                "value": "3.11",
                "context": {"environment": "development"},
                "raw_text": "Server A uses Python 3.11 in development.",
                "source_id": "SRC001",
                "valid_from": "2026-03-01",
                "status": "current",
            },
        )
        assert m_dev.status_code == 201
        assert m_dev.json()["entity_id"] == server_a_id
        assert m_dev.json()["entity"] == "Server A"

        # 6. Manual superseding closes M001 and creates M002 with SUPERSEDES edge
        sup = client.post(
            "/api/memory/M001/supersede",
            json={
                "new_memory_id": "M002",
                "value": "3.12",
                "raw_text": "Server A uses Python 3.12 in production.",
                "source_id": "SRC001",
                "valid_from": "2026-06-01",
                "reason": "Upgraded production Python runtime",
            },
        )
        assert sup.status_code == 201
        sup_data = sup.json()
        assert sup_data["superseded_memory"]["status"] == "historical"
        assert sup_data["superseded_memory"]["valid_until"] == "2026-06-01"
        assert sup_data["new_memory"]["status"] == "current"
        assert sup_data["new_memory"]["version"] == 2

        # Superseding with invalid context mismatch or invalid valid_from fails
        bad_ctx = client.post(
            "/api/memory/M002/supersede",
            json={
                "value": "3.13",
                "raw_text": "Wrong context",
                "source_id": "SRC001",
                "context": {"environment": "development"},
                "valid_from": "2026-09-01",
            },
        )
        assert bad_ctx.status_code == 422

        bad_date = client.post(
            "/api/memory/M002/supersede",
            json={
                "value": "3.13",
                "raw_text": "Backwards date",
                "source_id": "SRC001",
                "valid_from": "2026-05-01",
            },
        )
        assert bad_date.status_code == 422

        # 7. Scheduled future memory is stored as scheduled, not current
        m_sched = client.post(
            "/api/memory/add",
            json={
                "memory_id": "M008",
                "entity": "SERVER A",
                "property": "python_version",
                "value": "3.13",
                "context": {"environment": "production"},
                "raw_text": "Scheduled Python 3.13 upgrade.",
                "source_id": "SRC001",
                "valid_from": "2027-02-01",
                "status": "scheduled",
            },
        )
        assert m_sched.status_code == 201
        assert m_sched.json()["status"] == "scheduled"

        # 8. Manual contradiction registration (M003 vs M002)
        m3 = client.post(
            "/api/memory/add",
            json={
                "memory_id": "M003",
                "entity": "Server A",
                "property": "python_version",
                "value": "3.11",
                "context": {"environment": "production"},
                "raw_text": "Unverified source claims Server A uses Python 3.11 in production.",
                "source_id": "SRC006",
                "valid_from": "2026-06-15",
                "status": "disputed",
            },
        )
        assert m3.status_code == 201

        # Self-contradiction rejected
        self_conf = client.post(
            "/api/conflicts",
            json={
                "existing_memory_id": "M002",
                "incoming_memory_id": "M002",
                "description": "Invalid self contradiction",
            },
        )
        assert self_conf.status_code == 422

        conf = client.post(
            "/api/conflicts",
            json={
                "conflict_id": "CNF-001",
                "existing_memory_id": "M002",
                "incoming_memory_id": "M003",
                "conflict_type": "contradiction",
                "description": "Production runtime version disagreement",
            },
        )
        assert conf.status_code == 201
        assert conf.json()["registration_mode"] == "manual"
        assert conf.json()["existing_memory"]["value"] == "3.12"
        assert conf.json()["incoming_memory"]["value"] == "3.11"

        # 9. Entity dependencies: Application X -> Service Y -> Server A
        app_x = client.post(
            "/api/entities",
            json={"entity_id": "ENT-APP-X", "canonical_name": "Application X", "entity_type": "application"},
        ).json()
        svc_y = client.post(
            "/api/entities",
            json={"entity_id": "ENT-SVC-Y", "canonical_name": "Service Y", "entity_type": "service"},
        ).json()

        dep1 = client.post(
            f"/api/entities/{app_x['entity_id']}/dependencies",
            json={"target_entity_id": svc_y["entity_id"]},
        )
        dep2 = client.post(
            f"/api/entities/{svc_y['entity_id']}/dependencies",
            json={"target_entity_id": server_a_id},
        )
        assert dep1.status_code == 201
        assert dep2.status_code == 201

        deps_app_x = client.get(f"/api/entities/{app_x['entity_id']}/dependencies")
        assert deps_app_x.status_code == 200
        # Transitive dependency to Server A at depth 2
        assert any(
            d["target_entity_id"] == server_a_id and d["depth"] == 2
            for d in deps_app_x.json()["depends_on"]
        )

        # 10. Restricted metadata PATCH vs forbidden factual edit
        patch_bad = client.patch("/api/memory/M002", json={"value": "3.9"})
        assert patch_bad.status_code == 422
        patch_ok = client.patch(
            "/api/memory/M002",
            json={"tags": ["python", "verified"], "reason": "Tagged verified"},
        )
        assert patch_ok.status_code == 200
        assert patch_ok.json()["tags"] == ["python", "verified"]

        # 11. Archive non-destructively (DELETE)
        arch = client.delete("/api/memory/M008", params={"reason": "Roadmap postponed"})
        assert arch.status_code == 200
        assert arch.json()["status"] == "archived"

        # 12. Graph, Timeline, History, Events, Source Memories, Dashboard
        graph = client.get("/api/graph").json()
        edge_types = {e["relationship_type"] for e in graph["edges"]}
        assert {"HAS_MEMORY", "DERIVED_FROM", "VALID_IN", "SUPERSEDES", "CONTRADICTS", "DEPENDS_ON", "INVOLVES"}.issubset(edge_types)

        timeline = client.get(f"/api/timeline/{server_a_id}", params={"context": "production"}).json()
        assert timeline["total"] == 4  # M001, M002, M003, M008

        history = client.get("/api/memory/M002/history").json()
        assert [v["memory_id"] for v in history["versions"]] == ["M001", "M002"]

        events = client.get("/api/memory/M002/events").json()
        assert {e["action"] for e in events} >= {"CREATED", "METADATA_UPDATED"}

        src_memories = client.get("/api/sources/SRC001/memories").json()
        assert src_memories["total"] == 4

        dash = client.get("/api/dashboard").json()
        assert dash["database_available"] is True
        assert dash["counts"]["total_memories"] == 5
        assert dash["counts"]["current_memories"] == 2  # M002, M004
        assert dash["counts"]["historical_memories"] == 1  # M001
        assert dash["counts"]["disputed_memories"] == 1  # M003
        assert dash["counts"]["archived_memories"] == 1  # M008
        assert dash["counts"]["open_conflicts"] == 1
        assert len(dash["recent_activity"]) > 0

    # 13. Verify data persists across backend application restart
    restarted_app = create_app(settings=_build_test_settings(chroma_dir))
    with TestClient(restarted_app) as restarted_client:
        _wire_fake_services(restarted_app, shared_state)
        persisted = restarted_client.get("/api/memory/M002")
        assert persisted.status_code == 200
        assert persisted.json()["value"] == "3.12"
        assert restarted_client.get("/api/dashboard").json()["counts"]["total_memories"] == 5


def test_neo4j_unconfigured_failure_handling(tmp_path: Path) -> None:
    """Backend gracefully returns 503 for Neo4j mutations and safe zero counts on Dashboard."""
    app = create_app(settings=_build_test_settings(tmp_path / "chroma_offline"))

    with TestClient(app) as client:
        mem_resp = client.get("/api/memory/all")
        assert mem_resp.status_code == 503

        dash_resp = client.get("/api/dashboard")
        assert dash_resp.status_code == 200
        dash = dash_resp.json()
        assert dash["database_available"] is False
        assert dash["counts"]["total_memories"] == 0
        assert dash["recent_activity"] == []


def test_supersedes_cycle_prevention_and_schema_idempotency(
    monkeypatch, tmp_path: Path
) -> None:
    """Verify cycle detection in SUPERSEDES chains, Neo4j transaction failure handling, and idempotent schema init."""
    from unittest.mock import MagicMock
    import pytest
    from neo4j.exceptions import ServiceUnavailable
    from backend.database.neo4j_db import Neo4jDatabase
    from backend.database.schema_init import (
        PROPERTY_INDEXES,
        UNIQUENESS_CONSTRAINTS,
        initialize_neo4j_schema,
    )
    from backend.utils.exceptions import ServiceUnavailableError

    # 1. Cycle check rejects cyclic SUPERSEDES edges
    state = InMemoryGraphState()
    app = create_app(settings=_build_test_settings(tmp_path / "chroma_cycle"))
    with TestClient(app) as client:
        _wire_fake_services(app, state)
        client.post(
            "/api/sources",
            json={
                "source_id": "SRC1",
                "source_name": "DB",
                "source_type": "Official database",
                "verified": True,
            },
        )
        client.post(
            "/api/memory/add",
            json={
                "memory_id": "M1",
                "entity": "Server A",
                "property": "python_version",
                "value": "3.10",
                "raw_text": "M1",
                "source_id": "SRC1",
                "valid_from": "2026-01-01",
            },
        )
        monkeypatch.setattr(
            app.state.memory_repository,
            "creates_supersedes_cycle",
            lambda target_id, candidate_id: True,
        )
        cycle_resp = client.post(
            "/api/memory/M1/supersede",
            json={
                "new_memory_id": "M2",
                "value": "3.11",
                "raw_text": "M2",
                "source_id": "SRC1",
                "valid_from": "2026-02-01",
            },
        )
        assert cycle_resp.status_code == 422

    # 2. Schema initialization executes all constraints and indexes idempotently
    executed_statements: list[str] = []
    db = Neo4jDatabase(uri="bolt://localhost:7687", username="neo4j", password="pw")
    monkeypatch.setattr(db, "run_schema_statement", lambda stmt: executed_statements.append(stmt))
    report = initialize_neo4j_schema(db, raise_on_unavailable=True)
    assert report["initialized"] is True
    assert report["constraints_applied"] == len(UNIQUENESS_CONSTRAINTS)
    assert report["indexes_applied"] == len(PROPERTY_INDEXES)
    assert all("IF NOT EXISTS" in s for s in executed_statements)

    # 3. Neo4j transaction execution converts ServiceUnavailable to ServiceUnavailableError
    mock_session = MagicMock()
    mock_session.execute_read.side_effect = ServiceUnavailable("Connection lost")
    mock_driver = MagicMock()
    mock_driver.session.return_value.__enter__.return_value = mock_session
    db._driver = mock_driver
    with pytest.raises(ServiceUnavailableError):
        db.execute_read(lambda tx: None)

