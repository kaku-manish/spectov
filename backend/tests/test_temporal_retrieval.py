"""Phase 5 tests for temporal interval filtering, historical reconstruction, future scheduled separation, and corrected false claims."""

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


def _wire_temporal_app(tmp_path: Path):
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
    temp = TemporalExtractionEngine(default_timezone="Asia/Kolkata")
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
    return app, state


def test_temporal_current_historical_future_and_corrected_claims(tmp_path: Path) -> None:
    app, state = _wire_temporal_app(tmp_path)
    src = app.state.source_service.create_source(
        SourceCreateRequest(
            source_name="Engineering Changelog",
            source_type="Internal documentation",
            reliability_score=0.95,
            verified=True,
        )
    )
    mem_svc: MemoryService = app.state.memory_service

    # v1 historical: 3.10 from 2024-01-01 to 2025-01-01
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
    # Supersede with 3.12 effective 2025-01-01
    m_312 = mem_svc.supersede_memory(
        m_310.memory_id,
        MemorySupersedeRequest(
            value="3.12",
            raw_text="Server Demo upgraded to Python 3.12 in production starting Jan 2025.",
            source_id=src.source_id,
            valid_from="2025-01-01",
            reason="Upgraded production Python runtime",
        ),
    ).new_memory

    # Scheduled future migration to 3.14 starting 2030-01-01
    m_sched = mem_svc.create_memory(
        MemoryCreateRequest(
            entity="Server Demo",
            entity_type="infrastructure",
            property="python_version",
            value="3.14",
            raw_text="Server Demo will upgrade to Python 3.14 in 2030.",
            source_id=src.source_id,
            context={"environment": "production"},
            valid_from="2030-01-01",
            status=MemoryStatus.SCHEDULED,
        )
    )

    # Corrected erroneous old assertion that should NEVER resurface as valid truth in 2024
    m_err = mem_svc.create_memory(
        MemoryCreateRequest(
            entity="Server Demo",
            entity_type="infrastructure",
            property="python_version",
            value="2.7-typo",
            raw_text="Erroneous rumor claiming Server Demo used Python 2.7 in 2024.",
            source_id=src.source_id,
            context={"environment": "production"},
            valid_from="2024-01-01",
            status=MemoryStatus.HISTORICAL,
            metadata={"decision_action": "REPLACE", "corrected_by": m_310.memory_id},
        )
    )
    # Also create an unknown temporal precision memory on Server Unknown
    mem_svc.create_memory(
        MemoryCreateRequest(
            entity="Server Unknown",
            entity_type="infrastructure",
            property="python_version",
            value="3.9",
            raw_text="Server Unknown ran Python 3.9 at an unrecorded date.",
            source_id=src.source_id,
            context={"environment": "production"},
            valid_from=None,
            temporal_precision="unknown",
            status=MemoryStatus.CURRENT,
        )
    )

    client = TestClient(app)

    # 1. Current query gets ONLY 3.12 (not historical 3.10 and not scheduled 3.14)
    res_curr = client.post(
        "/api/query",
        json={"question": "What Python version does Server Demo use in production?", "reference_now": "2026-06-01"},
    )
    assert res_curr.status_code == 200
    body_curr = res_curr.json()
    sel_vals = [m["value"] for m in body_curr["selected_memories"]]
    assert sel_vals == ["3.12"]
    assert body_curr["scheduled_memories"][0]["memory_id"] == m_sched.memory_id

    # 2. Historical point-in-time query reconstructs 3.10 and excludes corrected false 2.7-typo claim
    res_hist = client.post(
        "/api/query",
        json={
            "question": "What Python version did Server Demo run on June 1, 2024?",
            "as_of_date": "2024-06-01",
            "reference_now": "2026-06-01",
        },
    )
    assert res_hist.status_code == 200
    body_hist = res_hist.json()
    hist_ids = [m["memory_id"] for m in body_hist["selected_memories"]]
    assert hist_ids == [m_310.memory_id]
    assert m_err.memory_id not in hist_ids
    assert "3.10" in body_hist["answer"]

    # 3. Pre-creation historical date returns safe abstention
    res_pre = client.post(
        "/api/query",
        json={
            "question": "What Python version did Server Demo run in January 2020?",
            "as_of_date": "2020-01-15",
            "reference_now": "2026-06-01",
        },
    )
    assert res_pre.status_code == 200
    assert res_pre.json()["insufficient_evidence"] is True

    # 4. Future migration query highlights scheduled record
    res_fut = client.post(
        "/api/query",
        json={"question": "When will Server Demo upgrade Python?", "reference_now": "2026-06-01"},
    )
    assert res_fut.status_code == 200
    assert any(m["memory_id"] == m_sched.memory_id for m in res_fut.json()["selected_memories"])

    # 5. History query returns ordered progression 3.10 -> 3.12
    res_chain = client.post(
        "/api/query",
        json={"question": "Show Python upgrade history of Server Demo"},
    )
    assert res_chain.status_code == 200
    chain_ids = [m["memory_id"] for m in res_chain.json()["selected_memories"]]
    assert m_310.memory_id in chain_ids
    assert m_312.memory_id in chain_ids

    # 6. Unknown temporal bounds produces warning/limitation
    res_unk = client.post(
        "/api/query",
        json={"question": "What Python version did Server Unknown use in production?"},
    )
    assert res_unk.status_code == 200
    assert any("unknown temporal" in lim.lower() for lim in res_unk.json()["limitations"])
