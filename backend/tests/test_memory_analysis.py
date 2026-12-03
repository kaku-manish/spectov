"""End-to-end API tests for Phase 3 analysis preview, confirmation, idempotency, and persistence."""

import json
from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.engines.context_extraction import ContextExtractionEngine
from backend.engines.entity_resolution import EntityResolutionEngine
from backend.engines.extraction import ExtractionEngine
from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.engines.semantic_matching import SemanticMatchingEngine
from backend.engines.temporal_extraction import TemporalExtractionEngine
from backend.main import create_app
from backend.services.embedding_service import EmbeddingService
from backend.services.entity_service import EntityService
from backend.services.graph_service import GraphService
from backend.services.memory_analysis_service import MemoryAnalysisService
from backend.services.memory_service import MemoryService
from backend.services.semantic_search_service import SemanticSearchService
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


def _wire_phase3_app(
    app,
    state: InMemoryGraphState,
    embeddings: EmbeddingService,
    mock_gemini_json: str,
) -> None:
    entity_repo = FakeEntityRepository(state)
    source_repo = FakeSourceRepository(state)
    memory_repo = FakeMemoryRepository(state)
    conflict_repo = FakeConflictRepository(state)
    graph_repo = FakeGraphRepository(state, memory_repo)

    audit_service = FakeAuditService(state)
    vector_service = VectorIndexService(app.state.chroma_db, embedding_service=embeddings)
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

    app.state.gemini_service._api_key = "test-key"
    app.state.gemini_service.extract_structured_json = MagicMock(
        return_value=mock_gemini_json
    )

    prop_engine = PropertyNormalizationEngine()
    ctx_engine = ContextExtractionEngine()
    temp_engine = TemporalExtractionEngine()
    extraction_engine = ExtractionEngine(
        gemini_service=app.state.gemini_service,
        property_engine=prop_engine,
        context_engine=ctx_engine,
        temporal_engine=temp_engine,
    )
    entity_resolver = EntityResolutionEngine(
        entity_repo=entity_repo,
        embedding_service=embeddings,
    )
    matching_engine = SemanticMatchingEngine(
        property_engine=prop_engine,
        context_engine=ctx_engine,
    )
    search_service = SemanticSearchService(
        chroma_db=app.state.chroma_db,
        memory_repo=memory_repo,  # type: ignore[arg-type]
        embedding_service=embeddings,
        matching_engine=matching_engine,
        property_engine=prop_engine,
        context_engine=ctx_engine,
    )
    analysis_service = MemoryAnalysisService(
        extraction_engine=extraction_engine,
        entity_resolution_engine=entity_resolver,
        semantic_search_service=search_service,
        memory_service=memory_service,
        entity_service=entity_service,
        source_service=source_service,
        vector_index_service=vector_service,
        memory_repo=memory_repo,  # type: ignore[arg-type]
    )

    app.state.embedding_service = embeddings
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
    app.state.extraction_engine = extraction_engine
    app.state.entity_resolution_engine = entity_resolver
    app.state.semantic_search_service = search_service
    app.state.memory_analysis_service = analysis_service


def test_analyze_preview_confirm_idempotency_and_persistence(tmp_path: Path) -> None:
    shared_state = InMemoryGraphState()
    chroma_dir = tmp_path / "chroma_analysis"
    embeddings = EmbeddingService()
    assert embeddings.initialize() is True

    mock_extraction = json.dumps(
        {
            "facts": [
                {
                    "entity": "server-a",
                    "entity_type": "infrastructure",
                    "property": "Python Runtime Version",
                    "value": "3.12",
                    "previous_value": "3.10",
                    "context": {"environment": "production"},
                    "event_type": "migration",
                    "valid_from": "2026-06-01",
                    "temporal_expression": "June 1, 2026",
                    "temporal_precision": "day",
                    "assertion_type": "affirmed",
                    "raw_text": "Server A migrated from Python 3.10 to Python 3.12 in production on June 1, 2026.",
                    "evidence_text": "migrated from Python 3.10 to Python 3.12",
                }
            ],
            "relationships": [
                {
                    "source_entity": "Application X",
                    "relationship_type": "DEPENDS_ON",
                    "target_entity": "Server A",
                    "evidence_text": "Application X depends on Server A",
                }
            ],
            "warnings": [],
        }
    )

    settings = Settings(
        app_name="MemoryMesh",
        app_version="0.1.0",
        app_env="test",
        chroma_path=chroma_dir,
        frontend_url="http://localhost:5173",
    )
    app = create_app(settings=settings)

    with TestClient(app) as client:
        _wire_phase3_app(app, shared_state, embeddings, mock_extraction)

        # Seed initial source + existing Python 3.10 memory
        client.post(
            "/api/sources",
            json={
                "source_id": "SRC001",
                "source_name": "CMDB",
                "source_type": "Official database",
                "verified": True,
            },
        )
        m1_resp = client.post(
            "/api/memory/add",
            json={
                "memory_id": "M001",
                "entity": "Server A",
                "entity_type": "infrastructure",
                "property": "python_version",
                "value": "3.10",
                "context": {"environment": "production"},
                "raw_text": "Server A uses Python 3.10 in production.",
                "source_id": "SRC001",
                "valid_from": "2026-01-01",
                "status": "current",
            },
        )
        m1 = m1_resp.json()
        # With loaded EmbeddingService, POST /api/memory/add synchronizes ChromaDB automatically
        assert m1["vector_status"] == "indexed"

        # Seed a pre-existing unindexed Neo4j record to verify controlled backfill still indexes pending rows
        app.state.memory_repository.create(
            {
                "memory_id": "M000",
                "entity_id": m1["entity_id"],
                "source_id": "SRC001",
                "context_id": m1["context_id"],
                "context_name": "production",
                "context_type": "environment",
                "normalized_key": "environment=production",
                "context_json": '{"environment": "production"}',
                "context_description": "Structured context (production)",
                "property": "operating_system",
                "value": "Ubuntu 22.04",
                "data_type": "string",
                "raw_text": "Server A runs Ubuntu 22.04 in production.",
                "confidence": None,
                "status": "current",
                "valid_from": "2026-01-01",
                "valid_until": None,
                "recorded_at": "2026-01-01T00:00:00Z",
                "updated_at": None,
                "version": 1,
                "tags": [],
                "metadata_json": "{}",
                "vector_status": "pending_index",
                "event_id": "EVT-TEST-M000",
                "event_action": "CREATED",
                "event_reason": "Pre-existing pending_index test record",
                "new_state_json": "{}",
            }
        )

        # Backfill M000 into ChromaDB
        bf = client.post("/api/index/backfill")
        assert bf.status_code == 200
        assert bf.json()["indexed"] == 1

        # 1. Read-only analyze must NOT mutate Neo4j or ChromaDB
        analyze_resp = client.post(
            "/api/memory/analyze",
            json={
                "text": "Server A migrated from Python 3.10 to Python 3.12 in production on June 1, 2026. Application X depends on Server A.",
                "source_id": "SRC001",
            },
        )
        assert analyze_resp.status_code == 200
        preview = analyze_resp.json()
        assert preview["status"] == "review_required"
        assert preview["processing_time_ms"] >= 0.0
        assert len(preview["extracted_facts"]) == 1
        assert preview["extracted_facts"][0]["property"] == "python_version"
        assert preview["entity_candidates"][0]["entity_id"] == m1["entity_id"]
        assert len(preview["related_memories"]) >= 1
        assert preview["related_memories"][0]["existing_memory_id"] == "M001"
        assert len(shared_state.memories) == 2  # Unchanged during analyze!

        # 2. Retrieve stored analysis preview
        get_preview = client.get(f"/api/analysis/{preview['analysis_id']}")
        assert get_preview.status_code == 200
        assert get_preview.json()["analysis_id"] == preview["analysis_id"]

        # 3. Confirm and save extracted fact as pending_review + relationship
        fact = preview["extracted_facts"][0]
        confirm_payload = {
            "analysis_id": preview["analysis_id"],
            "idempotency_key": "idem-key-001",
            "source_id": "SRC001",
            "facts": [
                {
                    "fact_id": fact["fact_id"],
                    "entity_id": m1["entity_id"],
                    "entity": "Server A",
                    "entity_type": "infrastructure",
                    "property": fact["property"],
                    "value": fact["value"],
                    "previous_value": fact["previous_value"],
                    "context": fact["context"],
                    "valid_from": fact["valid_from"],
                    "temporal_expression": fact["temporal_expression"],
                    "temporal_precision": fact["temporal_precision"],
                    "assertion_type": fact["assertion_type"],
                    "raw_text": fact["raw_text"],
                    "status": "pending_review",
                }
            ],
            "relationships": preview["extracted_relationships"],
        }
        confirm_resp = client.post("/api/memory/confirm", json=confirm_payload)
        assert confirm_resp.status_code == 201
        confirmed = confirm_resp.json()
        assert len(confirmed["stored_memories"]) == 1
        assert confirmed["stored_memories"][0]["status"] == "pending_review"
        assert confirmed["stored_memories"][0]["vector_status"] == "indexed"
        assert len(confirmed["stored_relationships"]) == 1
        # Original M001 must remain current (not automatically superseded in Phase 3)
        assert shared_state.memories["M001"]["status"] == "current"

        # 4. Duplicate submission with same idempotency_key is blocked
        dup_resp = client.post("/api/memory/confirm", json=confirm_payload)
        assert dup_resp.status_code == 409

        # 5. Entity resolve, embeddings status, index status, and dashboard metrics work
        res_resp = client.post(
            "/api/entities/resolve",
            json={"entity_name": "SERVER A", "use_semantic": False},
        )
        assert res_resp.status_code == 200
        assert res_resp.json()["entity_id"] == m1["entity_id"]

        emb_status = client.get("/api/status/embeddings").json()
        assert emb_status["status"] == "Connected"

        idx_status = client.get("/api/index/status").json()
        assert idx_status["indexed_count"] == 3
        assert idx_status["pending_index_count"] == 0

        dash = client.get("/api/dashboard").json()
        assert dash["analysis_metrics"]["total_analysis_requests"] == 1
        assert dash["analysis_metrics"]["total_extracted_facts"] == 1
        assert dash["indexing_summary"]["indexed_count"] == 3

    # 6. Verify both Neo4j state & ChromaDB semantic index persist after restart
    restarted_app = create_app(settings=settings)
    with TestClient(restarted_app) as client2:
        _wire_phase3_app(restarted_app, shared_state, embeddings, mock_extraction)
        sem_resp = client2.post(
            "/api/search/semantic",
            json={"query": "Which Python version is Server A running in production?"},
        )
        assert sem_resp.status_code == 200
        assert len(sem_resp.json()["results"]) >= 1
