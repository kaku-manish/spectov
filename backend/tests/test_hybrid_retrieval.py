"""Phase 5 tests for hybrid Neo4j + ChromaDB retrieval, ranking, property alignment, and API endpoints."""

from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.database.chroma_db import ChromaDatabase
from backend.engines.confidence import ConfidenceScoringEngine
from backend.engines.conflict_aware_retrieval import ConflictAwareRetrievalFilter
from backend.engines.context_extraction import ContextExtractionEngine
from backend.engines.context_reasoning import ContextReasoningEngine
from backend.engines.context_retrieval import ContextRetrievalFilter
from backend.engines.entity_resolution import EntityResolutionEngine
from backend.engines.extraction import ExtractionEngine
from backend.engines.graph_retrieval import GraphRetrievalEngine
from backend.engines.hybrid_retrieval import HybridRetrievalEngine
from backend.engines.memory_ranking import MemoryRankingEngine, RankingWeights
from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.engines.provenance_reasoning import ProvenanceReasoningEngine
from backend.engines.query_understanding import QueryUnderstandingEngine
from backend.engines.semantic_matching import SemanticMatchingEngine
from backend.engines.temporal_extraction import TemporalExtractionEngine
from backend.engines.temporal_retrieval import TemporalRetrievalFilter
from backend.main import create_app
from backend.models.entity import DependencyCreateRequest, EntityCreateRequest
from backend.models.memory import MemoryCreateRequest, MemoryStatus
from backend.models.source import SourceCreateRequest
from backend.services.answer_generation_service import AnswerGenerationService
from backend.services.citation_validation_service import CitationValidationService
from backend.services.context_assembly_service import ContextAssemblyService
from backend.services.conversation_service import ConversationService
from backend.services.decision_audit_service import DecisionAuditService
from backend.services.embedding_service import EmbeddingService
from backend.services.entity_service import EntityService
from backend.services.graph_service import GraphService
from backend.services.memory_analysis_service import MemoryAnalysisService
from backend.services.memory_service import MemoryService
from backend.services.policy_service import PolicyService
from backend.services.reasoning_service import ReasoningService
from backend.services.resolution_service import ResolutionService
from backend.services.retrieval_service import RetrievalService
from backend.services.retrieval_trace_service import RetrievalTraceService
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


def _wire_app(tmp_path: Path):
    settings = Settings(
        app_name="MemoryMesh",
        app_version="0.1.0",
        app_env="test",
        chroma_path=tmp_path / "chroma",
        answer_generation_enabled=False,
    )
    app = create_app(settings)
    state = InMemoryGraphState()
    embeddings = EmbeddingService(model_name="sentence-transformers/all-MiniLM-L6-v2")
    embeddings.initialize()
    chroma_db = ChromaDatabase(persist_directory=settings.chroma_path)
    chroma_db.initialize()

    entity_repo = FakeEntityRepository(state)
    source_repo = FakeSourceRepository(state)
    memory_repo = FakeMemoryRepository(state)
    conflict_repo = FakeConflictRepository(state)
    decision_repo = FakeDecisionRepository(state)
    graph_repo = FakeGraphRepository(state, memory_repo)

    audit_service = FakeAuditService(state)
    decision_audit = DecisionAuditService(audit_service=audit_service, neo4j_db=None)
    policy_service = PolicyService(settings)
    vector_service = VectorIndexService(chroma_db, embedding_service=embeddings)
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
    mock_gemini.is_configured = False

    entity_resolver = EntityResolutionEngine(entity_repo=entity_repo, embedding_service=embeddings)
    sem_search = SemanticSearchService(
        chroma_db=chroma_db,
        memory_repo=memory_repo,
        embedding_service=embeddings,
        matching_engine=SemanticMatchingEngine(property_engine=prop_engine, context_engine=ctx_engine),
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
        semantic_search_service=sem_search,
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

    ctx_reasoning = ContextReasoningEngine()
    policy_cfg = policy_service.get_policy()
    trace_service = RetrievalTraceService()
    qu_engine = QueryUnderstandingEngine(
        entity_repo=entity_repo,
        property_engine=prop_engine,
        context_engine=ctx_engine,
        temporal_engine=temp_engine,
        gemini_service=mock_gemini,
        embedding_service=embeddings,
    )
    graph_ret = GraphRetrievalEngine(
        memory_repo=memory_repo,
        entity_repo=entity_repo,
        source_repo=source_repo,
        conflict_repo=conflict_repo,
        decision_repo=decision_repo,
        property_engine=prop_engine,
        max_depth=3,
    )
    hybrid_ret = HybridRetrievalEngine(
        graph_retrieval=graph_ret,
        chroma_db=chroma_db,
        memory_repo=memory_repo,
        source_repo=source_repo,
        embedding_service=embeddings,
        property_engine=prop_engine,
        context_engine=ctx_engine,
    )
    ranking_engine = MemoryRankingEngine(
        weights=RankingWeights(),
        property_engine=prop_engine,
        context_reasoning=ctx_reasoning,
        provenance_engine=ProvenanceReasoningEngine(policy_cfg),
        confidence_engine=ConfidenceScoringEngine(
            policy_config=policy_cfg,
            context_reasoning=ctx_reasoning,
        ),
    )
    retrieval_service = RetrievalService(
        query_understanding=qu_engine,
        hybrid_retrieval=hybrid_ret,
        graph_retrieval=graph_ret,
        temporal_filter=TemporalRetrievalFilter(temp_engine),
        context_filter=ContextRetrievalFilter(ctx_reasoning),
        conflict_filter=ConflictAwareRetrievalFilter(property_engine=prop_engine, context_reasoning=ctx_reasoning),
        ranking_engine=ranking_engine,
        context_assembler=ContextAssemblyService(max_context_memories=10),
        trace_service=trace_service,
        policy_service=policy_service,
        memory_repo=memory_repo,
        source_repo=source_repo,
        conflict_repo=conflict_repo,
        decision_repo=decision_repo,
        reasoning_service=reasoning_service,
        property_engine=prop_engine,
    )
    answer_service = AnswerGenerationService(
        gemini_service=mock_gemini,
        citation_validator=CitationValidationService(),
        trace_service=trace_service,
        answer_generation_enabled=False,
        allow_general_knowledge_fallback=False,
    )

    app.state.settings = settings
    app.state.chroma_db = chroma_db
    app.state.embedding_service = embeddings
    app.state.entity_service = entity_service
    app.state.source_service = source_service
    app.state.memory_service = memory_service
    app.state.graph_service = graph_service
    app.state.reasoning_service = reasoning_service
    app.state.resolution_service = resolution_service
    app.state.retrieval_service = retrieval_service
    app.state.answer_generation_service = answer_service
    app.state.retrieval_trace_service = trace_service
    app.state.conversation_service = ConversationService(max_messages_per_conversation=12)
    app.state.memory_analysis_service = MemoryAnalysisService(
        extraction_engine=ExtractionEngine(
            gemini_service=mock_gemini,
            property_engine=prop_engine,
            context_engine=ctx_engine,
            temporal_engine=temp_engine,
        ),
        entity_resolution_engine=entity_resolver,
        semantic_search_service=sem_search,
        memory_service=memory_service,
        entity_service=entity_service,
        source_service=source_service,
        vector_index_service=vector_service,
        memory_repo=memory_repo,
        reasoning_service=reasoning_service,
        resolution_service=resolution_service,
    )
    app.state.semantic_search_service = sem_search
    return app, state


def _seed_sample(app) -> dict[str, str]:
    src_svc: SourceService = app.state.source_service
    ent_svc: EntityService = app.state.entity_service
    mem_svc: MemoryService = app.state.memory_service
    graph_svc: GraphService = app.state.graph_service

    src_doc = src_svc.create_source(
        SourceCreateRequest(
            source_name="Official Runbook",
            source_type="Internal documentation",
            reliability_score=0.95,
            verified=True,
        )
    )
    src_chat = src_svc.create_source(
        SourceCreateRequest(
            source_name="Dev Chat Note",
            source_type="Unverified source",
            reliability_score=0.45,
            verified=False,
        )
    )

    ent_srv = ent_svc.create_entity(
        EntityCreateRequest(canonical_name="Server Demo", entity_type="infrastructure")
    )
    ent_redis = ent_svc.create_entity(
        EntityCreateRequest(canonical_name="Redis Cluster", entity_type="service")
    )
    ent_db = ent_svc.create_entity(
        EntityCreateRequest(canonical_name="Postgres Primary", entity_type="database")
    )
    ent_api = ent_svc.create_entity(
        EntityCreateRequest(canonical_name="API Service", entity_type="application")
    )
    ent_billing = ent_svc.create_entity(
        EntityCreateRequest(canonical_name="Billing Portal", entity_type="application")
    )

    ent_svc.add_dependency(
        ent_api.entity_id,
        DependencyCreateRequest(
            target_entity_id=ent_db.entity_id,
            description="API reads Postgres",
        ),
    )
    ent_svc.add_dependency(
        ent_billing.entity_id,
        DependencyCreateRequest(
            target_entity_id=ent_api.entity_id,
            description="Billing depends on API",
        ),
    )

    m_py = mem_svc.create_memory(
        MemoryCreateRequest(
            entity="Server Demo",
            entity_type="infrastructure",
            property="python_version",
            value="3.12",
            raw_text="Server Demo runs Python 3.12 in production.",
            source_id=src_doc.source_id,
            context={"environment": "production"},
            valid_from="2025-01-01",
            status=MemoryStatus.CURRENT,
        )
    )
    m_os = mem_svc.create_memory(
        MemoryCreateRequest(
            entity="Server Demo",
            entity_type="infrastructure",
            property="operating_system",
            value="Ubuntu 24.04",
            raw_text="Server Demo runs Ubuntu 24.04 in production.",
            source_id=src_doc.source_id,
            context={"environment": "production"},
            valid_from="2025-01-01",
            status=MemoryStatus.CURRENT,
        )
    )
    m_cache = mem_svc.create_memory(
        MemoryCreateRequest(
            entity="Redis Cluster",
            entity_type="service",
            property="cache_backend",
            value="Redis 7.2 session token cache",
            raw_text="Redis Cluster caches user session tokens across microservices.",
            source_id=src_doc.source_id,
            context={"environment": "production"},
            valid_from="2025-01-01",
            status=MemoryStatus.CURRENT,
        )
    )
    return {
        "py": m_py.memory_id,
        "os": m_os.memory_id,
        "cache": m_cache.memory_id,
        "src_doc": src_doc.source_id,
        "src_chat": src_chat.source_id,
    }


def test_hybrid_retrieval_hydrates_from_graph_and_aligns_requested_property(tmp_path: Path) -> None:
    app, _ = _wire_app(tmp_path)
    ids = _seed_sample(app)
    client = TestClient(app)

    res = client.post(
        "/api/query/retrieve",
        json={"question": "What Python version does Server Demo use in production?"},
    )
    assert res.status_code == 200
    body = res.json()
    selected_ids = [item["memory_id"] for item in body["selected_memories"]]
    assert ids["py"] in selected_ids
    # Property alignment should keep operating_system out when asking explicitly about python_version
    assert ids["os"] not in selected_ids
    top_item = body["selected_memories"][0]
    assert top_item["ranking_factors"] is not None
    assert sum(body["trace"]["ranking_weights"].values()) == 1.0

    # Trace lookup endpoint works
    trace_res = client.get(f"/api/query/{body['query_id']}/trace")
    assert trace_res.status_code == 200
    assert trace_res.json()["query_id"] == body["query_id"]


def test_semantic_paraphrase_retrieval_and_evidence_inspection(tmp_path: Path) -> None:
    app, _ = _wire_app(tmp_path)
    ids = _seed_sample(app)
    client = TestClient(app)

    # Query paraphrases without naming "Redis Cluster" directly
    res = client.post(
        "/api/query/retrieve",
        json={"question": "Which system caches session tokens?"},
    )
    assert res.status_code == 200
    body = res.json()
    selected_ids = [item["memory_id"] for item in body["selected_memories"]]
    assert ids["cache"] in selected_ids

    # Full clickable citation evidence inspection endpoint
    ev_res = client.get(f"/api/memory/{ids['py']}/evidence")
    assert ev_res.status_code == 200
    ev = ev_res.json()
    assert ev["memory"]["memory_id"] == ids["py"]
    assert ev["source"]["source_name"] == "Official Runbook"
    assert ev["confidence"]["confidence_score"] > 0.7


def test_dependency_traversal_and_unknown_entity_noise_suppression(tmp_path: Path) -> None:
    app, _ = _wire_app(tmp_path)
    _seed_sample(app)
    client = TestClient(app)

    dep_res = client.post(
        "/api/query",
        json={"question": "Which applications would be affected if Postgres Primary fails?"},
    )
    assert dep_res.status_code == 200
    dep_body = dep_res.json()
    dep_names = [d["canonical_name"] for d in dep_body["dependency_paths"]]
    assert "API Service" in dep_names
    assert "Billing Portal" in dep_names
    assert "Billing Portal" in dep_body["answer"]

    unknown_res = client.post(
        "/api/query",
        json={"question": "What operating system does Server Q use?"},
    )
    assert unknown_res.status_code == 200
    unknown_body = unknown_res.json()
    assert unknown_body["insufficient_evidence"] is True
    assert unknown_body["answer_mode"] == "abstention"
    assert unknown_body["selected_memories"] == []
