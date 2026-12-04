"""Phase 5 end-to-end API tests for multi-turn conversations, strict session isolation, error handling, and dashboard query_metrics."""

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
from backend.models.memory import MemoryCreateRequest, MemoryStatus, MemorySupersedeRequest
from backend.models.source import SourceCreateRequest
from backend.services.answer_generation_service import AnswerGenerationService
from backend.services.citation_validation_service import CitationValidationService
from backend.services.context_assembly_service import ContextAssemblyService
from backend.services.conversation_service import ConversationService
from backend.services.decision_audit_service import DecisionAuditService
from backend.services.embedding_service import EmbeddingService
from backend.services.entity_service import EntityService
from backend.services.graph_service import GraphService
from backend.services.memory_service import MemoryService
from backend.services.policy_service import PolicyService
from backend.services.reasoning_service import ReasoningService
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


def _wire_conv_app(tmp_path: Path):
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
    chroma = ChromaDatabase(persist_directory=settings.chroma_path)
    chroma.initialize()

    entity_repo = FakeEntityRepository(state)
    source_repo = FakeSourceRepository(state)
    memory_repo = FakeMemoryRepository(state)
    conflict_repo = FakeConflictRepository(state)
    decision_repo = FakeDecisionRepository(state)
    graph_repo = FakeGraphRepository(state, memory_repo)

    audit = FakeAuditService(state)
    policy_svc = PolicyService(settings)
    vector_svc = VectorIndexService(chroma, embedding_service=embeddings)
    prop = PropertyNormalizationEngine()
    ctx = ContextExtractionEngine()
    temp = TemporalExtractionEngine()
    ent_svc = EntityService(entity_repo, audit_service=audit)
    src_svc = SourceService(source_repo, memory_repo=memory_repo)
    mem_svc = MemoryService(
        memory_repo=memory_repo,
        entity_service=ent_svc,
        source_service=src_svc,
        audit_service=audit,
        vector_service=vector_svc,
        property_engine=prop,
    )
    graph_svc = GraphService(
        graph_repo=graph_repo,
        conflict_repo=conflict_repo,
        memory_repo=memory_repo,
        entity_repo=entity_repo,
        audit_service=audit,
        vector_service=vector_svc,
    )
    mock_gemini = MagicMock()
    mock_gemini.is_configured = False
    ctx_reasoning = ContextReasoningEngine()
    policy_cfg = policy_svc.get_policy()
    traces = RetrievalTraceService()
    qu = QueryUnderstandingEngine(
        entity_repo=entity_repo,
        property_engine=prop,
        context_engine=ctx,
        temporal_engine=temp,
        gemini_service=mock_gemini,
        embedding_service=embeddings,
    )
    gret = GraphRetrievalEngine(
        memory_repo=memory_repo,
        entity_repo=entity_repo,
        source_repo=source_repo,
        conflict_repo=conflict_repo,
        decision_repo=decision_repo,
        property_engine=prop,
    )
    hret = HybridRetrievalEngine(
        graph_retrieval=gret,
        chroma_db=chroma,
        memory_repo=memory_repo,
        source_repo=source_repo,
        embedding_service=embeddings,
        property_engine=prop,
        context_engine=ctx,
    )
    rs = ReasoningService(
        policy_service=policy_svc,
        memory_repo=memory_repo,
        entity_repo=entity_repo,
        source_repo=source_repo,
        conflict_repo=conflict_repo,
        decision_repo=decision_repo,
        entity_resolver=EntityResolutionEngine(entity_repo=entity_repo, embedding_service=embeddings),
        semantic_search_service=SemanticSearchService(
            chroma_db=chroma,
            memory_repo=memory_repo,
            embedding_service=embeddings,
            matching_engine=SemanticMatchingEngine(property_engine=prop, context_engine=ctx),
        ),
        property_engine=prop,
        decision_audit_service=DecisionAuditService(audit_service=audit),
    )
    ret_svc = RetrievalService(
        query_understanding=qu,
        hybrid_retrieval=hret,
        graph_retrieval=gret,
        temporal_filter=TemporalRetrievalFilter(temp),
        context_filter=ContextRetrievalFilter(ctx_reasoning),
        conflict_filter=ConflictAwareRetrievalFilter(property_engine=prop, context_reasoning=ctx_reasoning),
        ranking_engine=MemoryRankingEngine(
            weights=RankingWeights(),
            property_engine=prop,
            context_reasoning=ctx_reasoning,
            provenance_engine=ProvenanceReasoningEngine(policy_cfg),
            confidence_engine=ConfidenceScoringEngine(
                policy_config=policy_cfg,
                context_reasoning=ctx_reasoning,
            ),
        ),
        context_assembler=ContextAssemblyService(max_context_memories=10),
        trace_service=traces,
        policy_service=policy_svc,
        memory_repo=memory_repo,
        source_repo=source_repo,
        conflict_repo=conflict_repo,
        decision_repo=decision_repo,
        reasoning_service=rs,
        property_engine=prop,
    )
    ans_svc = AnswerGenerationService(
        gemini_service=mock_gemini,
        citation_validator=CitationValidationService(),
        trace_service=traces,
        answer_generation_enabled=False,
    )
    app.state.source_service = src_svc
    app.state.memory_service = mem_svc
    app.state.retrieval_service = ret_svc
    app.state.answer_generation_service = ans_svc
    app.state.retrieval_trace_service = traces
    app.state.conversation_service = ConversationService(max_messages_per_conversation=12)
    app.state.graph_service = graph_svc
    return app, state


def test_multiturn_conversation_flow_isolation_and_dashboard_metrics(tmp_path: Path) -> None:
    app, state = _wire_conv_app(tmp_path)
    src = app.state.source_service.create_source(
        SourceCreateRequest(
            source_name="CMDB",
            source_type="Official database",
            reliability_score=0.95,
            verified=True,
        )
    )
    mem_svc: MemoryService = app.state.memory_service

    # Production upgrade 3.10 -> 3.12, plus development 3.11
    m_310 = mem_svc.create_memory(
        MemoryCreateRequest(
            entity="Server Demo",
            entity_type="infrastructure",
            property="python_version",
            value="3.10",
            raw_text="Server Demo originally ran Python 3.10 in production during 2024.",
            source_id=src.source_id,
            context={"environment": "production"},
            valid_from="2024-01-01",
            status=MemoryStatus.CURRENT,
        )
    )
    mem_svc.supersede_memory(
        m_310.memory_id,
        MemorySupersedeRequest(
            value="3.12",
            raw_text="Server Demo uses Python 3.12 in production.",
            source_id=src.source_id,
            valid_from="2025-01-01",
            reason="Python upgrade",
        ),
    )
    m_dev = mem_svc.create_memory(
        MemoryCreateRequest(
            entity="Server Demo",
            entity_type="infrastructure",
            property="python_version",
            value="3.11",
            raw_text="Server Demo uses Python 3.11 in development.",
            source_id=src.source_id,
            context={"environment": "development"},
            valid_from="2025-01-01",
            status=MemoryStatus.CURRENT,
        )
    )

    events_before = len(state.events)
    memories_before = len(state.memories)

    client = TestClient(app)

    # Create session
    c_res = client.post("/api/conversations", json={"title": "Server Demo Thread"})
    assert c_res.status_code == 201
    conv_id = c_res.json()["conversation_id"]

    # Turn 1: Production question
    t1 = client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"question": "What Python version does Server Demo use in production?"},
    )
    assert t1.status_code == 200
    assert "3.12" in t1.json()["answer"]

    # Turn 2: Follow-up shifting context to development
    t2 = client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"question": "What about development?"},
    )
    assert t2.status_code == 200
    assert [m["memory_id"] for m in t2.json()["selected_memories"]] == [m_dev.memory_id]
    assert "3.11" in t2.json()["answer"]

    # Turn 3: Follow-up referencing history
    t3 = client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"question": "What was it using before the upgrade?"},
    )
    assert t3.status_code == 200
    assert any(m["value"] == "3.10" for m in t3.json()["selected_memories"])

    # Factual stores strictly isolated from chat history
    assert len(state.events) == events_before
    assert len(state.memories) == memories_before

    # Fetch conversation list & details
    list_res = client.get("/api/conversations")
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 1
    assert list_res.json()["items"][0]["message_count"] == 6

    det_res = client.get(f"/api/conversations/{conv_id}")
    assert det_res.status_code == 200
    assert len(det_res.json()["messages"]) == 6

    # Dashboard includes live Phase 5 query metrics
    dash_res = client.get("/api/dashboard")
    assert dash_res.status_code == 200
    qm = dash_res.json()["query_metrics"]
    assert qm["total_questions_asked"] == 3
    assert qm["successfully_answered"] == 3
    assert qm["historical_retrieval_requests"] >= 1
    assert qm["context_specific_requests"] >= 2

    # Clean delete & 404 guards
    del_res = client.delete(f"/api/conversations/{conv_id}")
    assert del_res.status_code == 200
    assert client.get(f"/api/conversations/{conv_id}").status_code == 404
    assert client.get("/api/query/QRY-NOTFOUND/trace").status_code == 404
    assert client.get("/api/memory/MEM-NOTFOUND/evidence").status_code == 404
