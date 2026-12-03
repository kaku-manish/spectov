"""End-to-end API & ResolutionService tests for Phase 4 reasoning, decisions, conflicts, and vector sync."""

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
from backend.services.decision_audit_service import DecisionAuditService
from backend.services.embedding_service import EmbeddingService
from backend.services.entity_service import EntityService
from backend.services.graph_service import GraphService
from backend.services.memory_analysis_service import MemoryAnalysisService
from backend.services.memory_service import MemoryService
from backend.services.policy_service import PolicyService
from backend.services.reasoning_service import ReasoningService
from backend.services.resolution_service import ResolutionService
from backend.services.semantic_search_service import SemanticSearchService
from backend.services.source_service import SourceService
from backend.services.vector_index_service import VectorIndexService
from backend.tests.in_memory_store import (
    FakeAuditService,
    FakeConflictRepository,
    FakeDecisionRepository,
    FakeEntityRepository,
    FakeGraphRepository,
    FakeMemoryRepository,
    FakeSourceRepository,
    InMemoryGraphState,
)


def _wire_phase4_app(
    app,
    state: InMemoryGraphState,
    embeddings: EmbeddingService,
    mock_gemini_json: str = "[]",
) -> None:
    settings = app.state.settings
    entity_repo = FakeEntityRepository(state)
    source_repo = FakeSourceRepository(state)
    memory_repo = FakeMemoryRepository(state)
    conflict_repo = FakeConflictRepository(state)
    decision_repo = FakeDecisionRepository(state)
    graph_repo = FakeGraphRepository(state, memory_repo)

    audit_service = FakeAuditService(state)
    decision_audit = DecisionAuditService(audit_service=audit_service, neo4j_db=None)
    policy_service = PolicyService(settings)
    vector_service = VectorIndexService(app.state.chroma_db, embedding_service=embeddings)
    prop_engine = PropertyNormalizationEngine()
    ctx_engine = ContextExtractionEngine()
    temp_engine = TemporalExtractionEngine(default_timezone="Asia/Kolkata")

    entity_service = EntityService(entity_repo, audit_service=audit_service)
    source_service = SourceService(source_repo, memory_repo=memory_repo)
    memory_service = MemoryService(
        memory_repo=memory_repo,
        entity_service=entity_service,
        source_service=source_service,
        audit_service=audit_service,
        vector_service=vector_service,
        property_engine=prop_engine,
    )
    graph_service = GraphService(
        graph_repo=graph_repo,
        conflict_repo=conflict_repo,
        memory_repo=memory_repo,
        entity_repo=entity_repo,
        audit_service=audit_service,
        vector_service=vector_service,
    )

    mock_gemini = MagicMock()
    mock_gemini.extract_structured_json.return_value = mock_gemini_json

    extraction_engine = ExtractionEngine(
        gemini_service=mock_gemini,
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
    semantic_search = SemanticSearchService(
        chroma_db=app.state.chroma_db,
        memory_repo=memory_repo,
        embedding_service=embeddings,
        matching_engine=matching_engine,
        property_engine=prop_engine,
        context_engine=ctx_engine,
    )
    reasoning_service = ReasoningService(
        policy_service=policy_service,
        memory_repo=memory_repo,
        entity_repo=entity_repo,
        source_repo=source_repo,
        conflict_repo=conflict_repo,
        decision_repo=decision_repo,
        entity_resolver=entity_resolver,
        semantic_search_service=semantic_search,
        property_engine=prop_engine,
        decision_audit_service=decision_audit,
    )
    resolution_service = ResolutionService(
        memory_service=memory_service,
        entity_service=entity_service,
        source_service=source_service,
        graph_service=graph_service,
        memory_repo=memory_repo,
        conflict_repo=conflict_repo,
        decision_repo=decision_repo,
        reasoning_service=reasoning_service,
        vector_service=vector_service,
        audit_service=audit_service,
        decision_audit_service=decision_audit,
    )
    graph_service.set_reasoning_service(reasoning_service)
    analysis_service = MemoryAnalysisService(
        extraction_engine=extraction_engine,
        entity_resolution_engine=entity_resolver,
        semantic_search_service=semantic_search,
        memory_service=memory_service,
        entity_service=entity_service,
        source_service=source_service,
        vector_index_service=vector_service,
        memory_repo=memory_repo,
        reasoning_service=reasoning_service,
        resolution_service=resolution_service,
    )

    app.state.entity_repository = entity_repo
    app.state.source_repository = source_repo
    app.state.memory_repository = memory_repo
    app.state.conflict_repository = conflict_repo
    app.state.decision_repository = decision_repo
    app.state.graph_repository = graph_repo
    app.state.audit_service = audit_service
    app.state.decision_audit_service = decision_audit
    app.state.policy_service = policy_service
    app.state.vector_index_service = vector_service
    app.state.entity_service = entity_service
    app.state.source_service = source_service
    app.state.memory_service = memory_service
    app.state.graph_service = graph_service
    app.state.semantic_search_service = semantic_search
    app.state.reasoning_service = reasoning_service
    app.state.resolution_service = resolution_service
    app.state.memory_analysis_service = analysis_service


def _fake_embeddings() -> EmbeddingService:
    emb = EmbeddingService(model_name="all-MiniLM-L6-v2")
    emb._loaded = True
    emb._dimension = 384

    def _embed(text: str) -> list[float]:
        vec = [0.01] * 384
        lower = text.lower()
        if "postgres" in lower:
            vec[0] = 0.85
        if "mysql" in lower:
            vec[1] = 0.85
        if "mongo" in lower:
            vec[2] = 0.85
        if "backend" in lower:
            vec[3] = 0.85
        return vec

    emb.embed_text = _embed  # type: ignore[method-assign]
    emb.embed_batch = lambda items: [_embed(t) for t in items]  # type: ignore[method-assign]
    return emb


def test_reasoning_evaluate_apply_merge_update_replace_dispute_and_conflict_resolve(
    tmp_path: Path,
) -> None:
    app = create_app(Settings(app_env="test", chroma_path=str(tmp_path / "chroma")))
    state = InMemoryGraphState()
    embeddings = _fake_embeddings()

    with TestClient(app) as client:
        _wire_phase4_app(app, state, embeddings)

        # Register verified Deployment Log, Internal Docs, and Unverified Source
        dep_src = client.post(
            "/api/sources",
            json={
                "source_id": "SRC-DEP",
                "source_name": "CI/CD Pipeline",
                "source_type": "Deployment log",
                "verified": True,
            },
        ).json()
        doc_src = client.post(
            "/api/sources",
            json={
                "source_id": "SRC-DOC",
                "source_name": "Engineering Wiki",
                "source_type": "Internal documentation",
                "verified": True,
            },
        ).json()
        weak_src = client.post(
            "/api/sources",
            json={
                "source_id": "SRC-WEAK",
                "source_name": "Verified Official Chat Rumor",
                "source_type": "Unverified source",
                "verified": False,
            },
        ).json()

        # Register entity + dependent WebApp
        be_ent = client.post(
            "/api/entities",
            json={"entity_id": "ENT-BE", "canonical_name": "Backend", "entity_type": "service"},
        ).json()
        web_ent = client.post(
            "/api/entities",
            json={"entity_id": "ENT-WEB", "canonical_name": "WebApp", "entity_type": "application"},
        ).json()
        client.post(
            f"/api/entities/{web_ent['entity_id']}/dependencies",
            json={"target_entity_id": be_ent["entity_id"], "description": "Depends on Backend DB"},
        )

        # Check policies endpoint
        pol = client.get("/api/reasoning/policies")
        assert pol.status_code == 200
        assert pol.json()["policy_version"] == "1.0"
        assert pol.json()["auto_apply_decisions"] is False

        # 1. Clean ADD via /api/reasoning/evaluate + /api/decisions/{id}/apply
        eval_add = client.post(
            "/api/reasoning/evaluate",
            json={
                "entity": "Backend",
                "entity_id": "ENT-BE",
                "property": "database_version",
                "value": "PostgreSQL",
                "context": {"environment": "production"},
                "source_id": doc_src["source_id"],
                "valid_from": "2025-01-01",
                "temporal_precision": "day",
            },
        )
        assert eval_add.status_code == 200
        dec_add = eval_add.json()
        assert dec_add["recommended_action"] == "ADD"
        assert dec_add["affected_entities"][0]["entity_id"] == "ENT-WEB"

        applied_add = client.post(
            f"/api/decisions/{dec_add['decision_id']}/apply",
            json={"actor": "admin"},
        )
        assert applied_add.status_code == 200
        mem_1 = applied_add.json()["stored_memories"][0]
        assert mem_1["status"] == "current"

        # Idempotency check: re-applying same decision is blocked
        replay_add = client.post(
            f"/api/decisions/{dec_add['decision_id']}/apply",
            json={"actor": "admin"},
        )
        assert replay_add.status_code == 409

        # Confidence & impact inspection endpoints
        conf_res = client.get(f"/api/memory/{mem_1['memory_id']}/confidence")
        assert conf_res.status_code == 200
        assert "factors" in conf_res.json()

        imp_res = client.get(f"/api/memory/{mem_1['memory_id']}/impact")
        assert imp_res.status_code == 200
        assert len(imp_res.json()["potentially_affected_entities"]) == 1

        # 2. Independent MERGE corroboration boosts provenance without duplicate active node
        eval_merge = client.post(
            "/api/reasoning/evaluate",
            json={
                "entity": "Backend",
                "entity_id": "ENT-BE",
                "property": "db",
                "value": "Postgres",
                "context": {"env": "prod"},
                "source_id": dep_src["source_id"],
                "valid_from": "2025-01-01",
                "temporal_precision": "day",
            },
        )
        assert eval_merge.status_code == 200
        dec_merge = eval_merge.json()
        assert dec_merge["recommended_action"] == "MERGE"

        applied_merge = client.post(
            f"/api/decisions/{dec_merge['decision_id']}/apply",
            json={"actor": "admin"},
        )
        assert applied_merge.status_code == 200
        assert applied_merge.json()["stored_memories"][0]["memory_id"] == mem_1["memory_id"]
        assert len(
            applied_merge.json()["stored_memories"][0]["metadata"]["supporting_source_ids"]
        ) == 2

        # 3. REPLACE guardstones: confirm_replace=False rejected; unverified over verified rejected; verified + confirm_replace=True succeeds
        eval_corr = client.post(
            "/api/reasoning/evaluate",
            json={
                "entity": "Backend",
                "entity_id": "ENT-BE",
                "property": "database_version",
                "value": "PostgreSQL 16",
                "context": {"environment": "production"},
                "raw_text": "Correction: Backend actually runs PostgreSQL 16 in production.",
                "source_id": dep_src["source_id"],
                "valid_from": "2025-01-01",
                "temporal_precision": "day",
                "event_type": "correction",
            },
        )
        assert eval_corr.status_code == 200
        dec_corr = eval_corr.json()
        assert dec_corr["recommended_action"] == "REPLACE"

        no_confirm = client.post(
            f"/api/decisions/{dec_corr['decision_id']}/apply",
            json={"actor": "admin", "confirm_replace": False},
        )
        assert no_confirm.status_code == 422

        sys_blocked = client.post(
            f"/api/decisions/{dec_corr['decision_id']}/apply",
            json={"actor": "system", "confirm_replace": True},
        )
        assert sys_blocked.status_code == 422

        unverified_override = client.post(
            f"/api/decisions/{dec_corr['decision_id']}/apply",
            json={
                "actor": "admin",
                "source_id": weak_src["source_id"],
                "confirm_replace": True,
            },
        )
        assert unverified_override.status_code == 422

        ok_replace = client.post(
            f"/api/decisions/{dec_corr['decision_id']}/apply",
            json={"actor": "admin", "confirm_replace": True},
        )
        assert ok_replace.status_code == 200
        mem_corr = ok_replace.json()["stored_memories"][0]
        assert mem_corr["status"] == "current"
        assert ok_replace.json()["corrected_memory"]["status"] == "archived"

        # 4. DISPUTE creates Conflict node + /api/conflicts/{id}/evaluate + /api/conflicts/{id}/resolve
        eval_disp = client.post(
            "/api/reasoning/evaluate",
            json={
                "entity": "Backend",
                "entity_id": "ENT-BE",
                "property": "database_version",
                "value": "MySQL",
                "context": {"environment": "production"},
                "source_id": doc_src["source_id"],
                "valid_from": "2025-01-01",
                "temporal_precision": "day",
            },
        )
        dec_disp = eval_disp.json()
        assert dec_disp["recommended_action"] == "DISPUTE"
        applied_disp = client.post(
            f"/api/decisions/{dec_disp['decision_id']}/apply",
            json={"actor": "admin"},
        )
        assert applied_disp.status_code == 200
        cnf_id = applied_disp.json()["conflict_id"]
        assert cnf_id is not None

        cnf_eval = client.get(f"/api/conflicts/{cnf_id}/evaluate")
        assert cnf_eval.status_code == 200

        cnf_res = client.post(
            f"/api/conflicts/{cnf_id}/resolve",
            json={
                "action": "retain_existing",
                "reason": "Verified PostgreSQL 16 via deployment audit",
                "actor": "admin",
            },
        )
        assert cnf_res.status_code == 200
        assert cnf_res.json()["status"] == "resolved"
        assert cnf_res.json()["incoming_memory"]["status"] == "rejected"

        # Verify Graph includes MemoryDecision nodes & Dashboard tracks Phase 4 metrics
        graph = client.get("/api/graph").json()
        assert any(n["node_type"] == "MemoryDecision" for n in graph["nodes"])

        dash = client.get("/api/dashboard").json()
        assert dash["counts"]["total_decisions"] >= 4
        assert dash["counts"]["resolved_conflicts"] >= 1
        assert "decisions_by_operation" in dash["decision_metrics"]

        # Verify GET /api/decisions list
        decs_list = client.get("/api/decisions").json()
        assert decs_list["total"] >= 4


def test_analysis_batch_self_contradiction_and_confirm_boundary_preserved(
    tmp_path: Path,
) -> None:
    app = create_app(Settings(app_env="test", chroma_path=str(tmp_path / "chroma")))
    state = InMemoryGraphState()
    embeddings = _fake_embeddings()

    mock_facts = json.dumps(
        {
            "facts": [
                {
                    "entity": "Backend",
                    "entity_type": "service",
                    "property": "database_version",
                    "value": "PostgreSQL",
                    "context": {"environment": "production"},
                    "valid_from": "2026-01-01",
                    "temporal_precision": "day",
                    "assertion_type": "affirmed",
                    "raw_text": "Backend uses PostgreSQL in production.",
                },
                {
                    "entity": "Backend",
                    "entity_type": "service",
                    "property": "database_version",
                    "value": "MySQL",
                    "context": {"environment": "production"},
                    "valid_from": "2026-01-01",
                    "temporal_precision": "day",
                    "assertion_type": "affirmed",
                    "raw_text": "Backend uses MySQL in production.",
                },
            ],
            "relationships": [],
        }
    )

    with TestClient(app) as client:
        _wire_phase4_app(app, state, embeddings, mock_gemini_json=mock_facts)
        src = client.post(
            "/api/sources",
            json={
                "source_id": "SRC-DEP",
                "source_name": "Deploy Log",
                "source_type": "Deployment log",
                "verified": True,
            },
        ).json()

        analyze_res = client.post(
            "/api/memory/analyze",
            json={
                "text": "Backend uses PostgreSQL in production and Backend uses MySQL in production.",
                "source_id": src["source_id"],
            },
        )
        assert analyze_res.status_code == 200
        preview = analyze_res.json()
        assert len(preview["decisions"]) == 2
        # First fact clean ADD, second fact catches intra-batch contradiction against first!
        assert preview["decisions"][0]["recommended_action"] == "ADD"
        assert preview["decisions"][1]["recommended_action"] == "DISPUTE"

        # Existing Phase 3.1 protection: client cannot directly pass status="current"
        bad_confirm = client.post(
            "/api/memory/confirm",
            json={
                "analysis_id": preview["analysis_id"],
                "idempotency_key": "k-bad",
                "source_id": src["source_id"],
                "facts": [
                    {
                        "entity": "Backend",
                        "property": "database_version",
                        "value": "PostgreSQL",
                        "raw_text": "Backend uses PostgreSQL in production.",
                        "status": "current",
                    }
                ],
                "relationships": [],
            },
        )
        assert bad_confirm.status_code == 422

        # Phase 4 apply_decision=True executes cleanly via ResolutionService
        ok_confirm = client.post(
            "/api/memory/confirm",
            json={
                "analysis_id": preview["analysis_id"],
                "idempotency_key": "k-good",
                "source_id": src["source_id"],
                "facts": [
                    {
                        "fact_id": preview["fact_analyses"][0]["fact"]["fact_id"],
                        "entity": "Backend",
                        "entity_type": "service",
                        "property": "database_version",
                        "value": "PostgreSQL",
                        "context": {"environment": "production"},
                        "valid_from": "2026-01-01",
                        "temporal_precision": "day",
                        "raw_text": "Backend uses PostgreSQL in production.",
                        "decision_id": preview["decisions"][0]["decision_id"],
                        "apply_decision": True,
                    }
                ],
                "relationships": [],
            },
        )
        assert ok_confirm.status_code == 201
        confirm_body = ok_confirm.json()
        assert len(confirm_body["applied_decisions"]) == 1
        assert confirm_body["stored_memories"][0]["status"] == "current"

        # Verify GET /api/reasoning/pending works on existing pending_review memories
        pend_mem = client.post(
            "/api/memory/add",
            json={
                "entity": "Backend",
                "property": "database_version",
                "value": "SQLite",
                "context": {"environment": "production"},
                "raw_text": "Maybe SQLite?",
                "source_id": src["source_id"],
                "status": "pending_review",
            },
        )
        assert pend_mem.status_code == 201
        pending_eval = client.get("/api/reasoning/pending")
        assert pending_eval.status_code == 200
        assert pending_eval.json()["total"] >= 1
