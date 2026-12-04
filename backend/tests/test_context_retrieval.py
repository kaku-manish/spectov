"""Phase 5 tests for context-scoped filtering, multi-context disambiguation, and domain separation."""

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


def _wire_context_app(tmp_path: Path):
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
    app.state.conversation_service = ConversationService()
    app.state.graph_service = graph_svc
    return app


def test_context_scoping_separation_and_multi_context_clarification(tmp_path: Path) -> None:
    app = _wire_context_app(tmp_path)
    src = app.state.source_service.create_source(
        SourceCreateRequest(
            source_name="CMDB Environments",
            source_type="Official database",
            reliability_score=0.96,
            verified=True,
        )
    )
    mem_svc: MemoryService = app.state.memory_service

    # Multi-environment Server Demo
    m_prod = mem_svc.create_memory(
        MemoryCreateRequest(
            entity="Server Demo",
            entity_type="infrastructure",
            property="python_version",
            value="3.12",
            raw_text="Server Demo runs Python 3.12 in production.",
            source_id=src.source_id,
            context={"environment": "production"},
            valid_from="2025-01-01",
            status=MemoryStatus.CURRENT,
        )
    )
    m_dev = mem_svc.create_memory(
        MemoryCreateRequest(
            entity="Server Demo",
            entity_type="infrastructure",
            property="python_version",
            value="3.11",
            raw_text="Server Demo runs Python 3.11 in development.",
            source_id=src.source_id,
            context={"environment": "development"},
            valid_from="2025-01-01",
            status=MemoryStatus.CURRENT,
        )
    )
    m_global = mem_svc.create_memory(
        MemoryCreateRequest(
            entity="Server Demo",
            entity_type="infrastructure",
            property="python_version",
            value="3.10-default",
            raw_text="Legacy global default Python 3.10 note for Server Demo.",
            source_id=src.source_id,
            context={},
            valid_from="2025-01-01",
            status=MemoryStatus.CURRENT,
        )
    )

    # Domain separation on Alice Chen
    m_de = mem_svc.create_memory(
        MemoryCreateRequest(
            entity="Alice Chen",
            entity_type="person",
            property="known_skill",
            value="Python",
            raw_text="Alice Chen uses Python for data engineering.",
            source_id=src.source_id,
            context={"domain": "data_engineering"},
            valid_from="2025-01-01",
            status=MemoryStatus.CURRENT,
        )
    )
    mem_svc.create_memory(
        MemoryCreateRequest(
            entity="Alice Chen",
            entity_type="person",
            property="known_skill",
            value="Kotlin",
            raw_text="Alice Chen uses Kotlin for Android development.",
            source_id=src.source_id,
            context={"domain": "android_development"},
            valid_from="2025-01-01",
            status=MemoryStatus.CURRENT,
        )
    )

    client = TestClient(app)

    # 1. Production query isolates ONLY m_prod, excludes m_dev and defers m_global
    r_prod = client.post(
        "/api/query",
        json={"question": "What Python version does Server Demo use in production?"},
    )
    assert r_prod.status_code == 200
    assert [m["memory_id"] for m in r_prod.json()["selected_memories"]] == [m_prod.memory_id]
    assert m_dev.memory_id in [c["memory_id"] for c in r_prod.json()["retrieval_trace"]["excluded_candidates"]]
    assert m_global.memory_id not in [m["memory_id"] for m in r_prod.json()["selected_memories"]]

    # 2. Context override cleanly selects development
    r_dev = client.post(
        "/api/query",
        json={
            "question": "What Python version does Server Demo use?",
            "context_override": {"environment": "development"},
        },
    )
    assert r_dev.status_code == 200
    assert [m["memory_id"] for m in r_dev.json()["selected_memories"]] == [m_dev.memory_id]

    # 3. Unspecified context across coexisting environments requests clarification
    r_ambig = client.post(
        "/api/query",
        json={"question": "What Python version does Server Demo use?"},
    )
    assert r_ambig.status_code == 200
    body_ambig = r_ambig.json()
    assert body_ambig["clarification_needed"] is True
    assert "3.11" in body_ambig["answer"] and "3.12" in body_ambig["answer"]

    # 4. Domain separation: data engineering isolates Python over Kotlin
    r_de = client.post(
        "/api/query",
        json={"question": "What language does Alice Chen use for data engineering?"},
    )
    assert r_de.status_code == 200
    assert [m["memory_id"] for m in r_de.json()["selected_memories"]] == [m_de.memory_id]
