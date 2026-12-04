"""Phase 5 tests for conflict-aware filtering, rejected/archived isolation, provenance, confidence, and decision audits."""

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
from backend.models.confidence import ConfidenceBreakdown, ConfidenceFactors
from backend.models.conflict import ConflictCreateRequest
from backend.models.decision import DecisionOperation, MemoryDecisionResponse
from backend.models.reasoning import ConflictClassification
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


def _wire_conflict_app(tmp_path: Path):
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
    app.state.decision_repo = decision_repo
    return app


def test_conflict_aware_retrieval_and_audit_explanation(tmp_path: Path) -> None:
    app = _wire_conflict_app(tmp_path)
    src_auth = app.state.source_service.create_source(
        SourceCreateRequest(
            source_name="Authoritative CMDB",
            source_type="Official database",
            reliability_score=0.95,
            verified=True,
        )
    )
    src_rumor = app.state.source_service.create_source(
        SourceCreateRequest(
            source_name="Unverified Chat Note",
            source_type="Unverified source",
            reliability_score=0.35,
            verified=False,
        )
    )

    mem_svc: MemoryService = app.state.memory_service
    m_curr = mem_svc.create_memory(
        MemoryCreateRequest(
            entity="Server Demo",
            entity_type="infrastructure",
            property="python_version",
            value="3.12",
            raw_text="Server Demo runs Python 3.12 in production.",
            source_id=src_auth.source_id,
            context={"environment": "production"},
            valid_from="2025-01-01",
            status=MemoryStatus.CURRENT,
        )
    )
    m_disp = mem_svc.create_memory(
        MemoryCreateRequest(
            entity="Server Demo",
            entity_type="infrastructure",
            property="python_version",
            value="3.8",
            raw_text="Unverified chat claimed Server Demo runs Python 3.8 in production.",
            source_id=src_rumor.source_id,
            context={"environment": "production"},
            valid_from="2025-02-01",
            status=MemoryStatus.DISPUTED,
        )
    )
    m_rej = mem_svc.create_memory(
        MemoryCreateRequest(
            entity="Server Demo",
            entity_type="infrastructure",
            property="python_version",
            value="3.9-rejected",
            raw_text="Low-reliability guess saying Server Demo uses Python 3.9 in production.",
            source_id=src_rumor.source_id,
            context={"environment": "production"},
            valid_from="2025-03-01",
            status=MemoryStatus.REJECTED,
        )
    )

    app.state.graph_service.register_conflict(
        ConflictCreateRequest(
            existing_memory_id=m_curr.memory_id,
            incoming_memory_id=m_disp.memory_id,
            conflict_type="contradiction",
            description="Production Python version 3.12 vs unverified 3.8.",
            mark_incoming_disputed=False,
        )
    )
    app.state.decision_repo.save(
        MemoryDecisionResponse(
            decision_id="DEC-PHASE5-AUDIT",
            recommended_action=DecisionOperation.REJECT,
            selected_action=DecisionOperation.REJECT,
            execution_status="executed",
            conflict_type=ConflictClassification.DIRECT_CONTRADICTION,
            incoming_memory={
                "entity": "Server Demo",
                "entity_id": m_curr.entity_id,
                "property": "python_version",
                "value": "3.9-rejected",
                "raw_text": m_rej.raw_text,
            },
            matched_memory_ids=[m_curr.memory_id, m_rej.memory_id],
            resulting_memory_ids=[m_rej.memory_id],
            reason_codes=["UNVERIFIED_CONTRADICTS_VERIFIED"],
            explanation="Rejected unverified 3.9 rumor against verified CMDB 3.12.",
            confidence=ConfidenceBreakdown(
                confidence_score=0.91,
                strength_band="high",
                factors=ConfidenceFactors(
                    source_reliability=0.95,
                    independent_corroboration=0.8,
                    temporal_quality=0.9,
                    context_quality=0.9,
                    evidence_consistency=0.9,
                ),
            ),
            created_at="2025-03-02T00:00:00Z",
            executed_at="2025-03-02T00:00:00Z",
        )
    )

    client = TestClient(app)

    # 1. Current query discloses disputed claim & open conflict, keeps rejected hidden
    r_curr = client.post(
        "/api/query",
        json={"question": "What Python version does Server Demo use in production?"},
    )
    assert r_curr.status_code == 200
    b_curr = r_curr.json()
    assert [m["memory_id"] for m in b_curr["selected_memories"]] == [m_curr.memory_id]
    assert [m["memory_id"] for m in b_curr["conflicting_memories"]] == [m_disp.memory_id]
    assert m_rej.memory_id not in [m["memory_id"] for m in b_curr["selected_memories"] + b_curr["conflicting_memories"]]
    assert len(b_curr["conflict_notes"]) >= 1

    # 2. Explicit conflict inspection surfaces both authoritative and disputed evidence
    r_conf = client.post(
        "/api/query",
        json={"question": "Are there unresolved conflicts on Server Demo?"},
    )
    assert r_conf.status_code == 200
    conf_sel_ids = {m["memory_id"] for m in r_conf.json()["selected_memories"]}
    assert m_curr.memory_id in conf_sel_ids and m_disp.memory_id in conf_sel_ids

    # 3. Decision explanation audit query CAN inspect why rejected claim was rejected
    r_dec = client.post(
        "/api/query",
        json={"question": "Why was Python 3.9 rejected on Server Demo?"},
    )
    assert r_dec.status_code == 200
    b_dec = r_dec.json()
    assert len(b_dec["decision_explanations"]) >= 1
    assert any(d["decision_id"] == "DEC-PHASE5-AUDIT" for d in b_dec["decision_explanations"])

    # 4. Source provenance query exposes verified source details
    r_src = client.post(
        "/api/query",
        json={"question": "Where did the Server Demo Python 3.12 memory come from?"},
    )
    assert r_src.status_code == 200
    assert "Authoritative CMDB" in r_src.json()["answer"]

    # 5. Confidence explanation exposes heuristic evidence strength without false statistical claims
    r_conf_exp = client.post(
        "/api/query",
        json={"question": "How confident is the system about Server Demo's Python version?"},
    )
    assert r_conf_exp.status_code == 200
    assert "heuristic" in r_conf_exp.json()["answer"].lower()
