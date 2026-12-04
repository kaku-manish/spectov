"""Phase 5 controlled benchmark & Baseline Vector RAG comparison script.

Runs in an isolated temporary evaluation namespace (InMemoryGraphState + temp ChromaDB)
so neither persistent storage nor operational runtime query_metrics are polluted.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
import tempfile
import time
from typing import Any
from unittest.mock import MagicMock

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import Settings, load_settings  # noqa: E402
from backend.database.chroma_db import ChromaDatabase  # noqa: E402
from backend.engines.confidence import ConfidenceScoringEngine  # noqa: E402
from backend.engines.conflict_aware_retrieval import ConflictAwareRetrievalFilter  # noqa: E402
from backend.engines.context_extraction import ContextExtractionEngine  # noqa: E402
from backend.engines.context_reasoning import ContextReasoningEngine  # noqa: E402
from backend.engines.context_retrieval import ContextRetrievalFilter  # noqa: E402
from backend.engines.entity_resolution import EntityResolutionEngine  # noqa: E402
from backend.engines.graph_retrieval import GraphRetrievalEngine  # noqa: E402
from backend.engines.hybrid_retrieval import HybridRetrievalEngine  # noqa: E402
from backend.engines.memory_ranking import MemoryRankingEngine, RankingWeights  # noqa: E402
from backend.engines.property_normalization import PropertyNormalizationEngine  # noqa: E402
from backend.engines.provenance_reasoning import ProvenanceReasoningEngine  # noqa: E402
from backend.engines.query_understanding import QueryUnderstandingEngine  # noqa: E402
from backend.engines.semantic_matching import (  # noqa: E402
    SemanticMatchingEngine,
    cosine_distance_to_similarity,
)
from backend.engines.temporal_extraction import TemporalExtractionEngine  # noqa: E402
from backend.engines.temporal_retrieval import TemporalRetrievalFilter  # noqa: E402
from backend.models.confidence import ConfidenceBreakdown, ConfidenceFactors  # noqa: E402
from backend.models.conflict import ConflictCreateRequest  # noqa: E402
from backend.models.decision import DecisionOperation, MemoryDecisionResponse  # noqa: E402
from backend.models.reasoning import ConflictClassification  # noqa: E402
from backend.models.entity import DependencyCreateRequest, EntityCreateRequest  # noqa: E402
from backend.models.memory import MemoryCreateRequest, MemoryStatus, MemorySupersedeRequest  # noqa: E402
from backend.models.query import QueryRequest  # noqa: E402
from backend.models.source import SourceCreateRequest  # noqa: E402
from backend.services.answer_generation_service import AnswerGenerationService  # noqa: E402
from backend.services.citation_validation_service import CitationValidationService  # noqa: E402
from backend.services.context_assembly_service import ContextAssemblyService  # noqa: E402
from backend.services.decision_audit_service import DecisionAuditService  # noqa: E402
from backend.services.embedding_service import EmbeddingService  # noqa: E402
from backend.services.entity_service import EntityService  # noqa: E402
from backend.services.gemini_service import GeminiService  # noqa: E402
from backend.services.graph_service import GraphService  # noqa: E402
from backend.services.memory_service import MemoryService  # noqa: E402
from backend.services.policy_service import PolicyService  # noqa: E402
from backend.services.reasoning_service import ReasoningService  # noqa: E402
from backend.services.retrieval_service import RetrievalService  # noqa: E402
from backend.services.retrieval_trace_service import RetrievalTraceService  # noqa: E402
from backend.services.semantic_search_service import SemanticSearchService  # noqa: E402
from backend.services.source_service import SourceService  # noqa: E402
from backend.services.vector_index_service import VectorIndexService  # noqa: E402
from backend.tests.in_memory_store import (  # noqa: E402
    FakeAuditService,
    FakeConflictRepository,
    FakeDecisionRepository,
    FakeEntityRepository,
    FakeGraphRepository,
    FakeMemoryRepository,
    FakeSourceRepository,
    InMemoryGraphState,
)


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil(0.95 * len(ordered)) - 1))
    return round(ordered[idx], 2)


class BaselineVectorRAG:
    """Evaluation-only naive vector RAG pipeline: Query -> Embedding -> ChromaDB top-k -> Naive Answer."""

    def __init__(
        self,
        *,
        chroma_db: ChromaDatabase,
        embeddings: EmbeddingService,
        memory_repo: FakeMemoryRepository,
        top_k: int = 3,
    ) -> None:
        self._chroma = chroma_db
        self._embeddings = embeddings
        self._memory_repo = memory_repo
        self._top_k = top_k

    def evaluate_query(self, question: str) -> dict[str, Any]:
        t0 = time.perf_counter()
        vec = self._embeddings.embed_text(question)
        hits = self._chroma.query_similar(embedding=vec, top_k=self._top_k, where=None)
        ret_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        retrieved_ids: list[str] = []
        values_found: list[str] = []
        text_parts: list[str] = []
        for h in hits:
            mid = h["memory_id"]
            mem = self._memory_repo.get_by_id(mid)
            if mem is not None:
                retrieved_ids.append(mid)
                values_found.append(mem.value)
                text_parts.append(f"{mem.entity} {mem.property}={mem.value} [{mid}]")

        # Naive RAG assumes top vector matches answer the question without abstention/temporal/conflict guards
        top_answer = "; ".join(text_parts) if text_parts else "No matches."
        total_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "retrieved_ids": retrieved_ids,
            "citations": list(retrieved_ids),
            "answer": top_answer,
            "insufficient_evidence": len(retrieved_ids) == 0,
            "conflict_notes": [],
            "limitations": [],
            "retrieval_latency_ms": ret_ms,
            "end_to_end_latency_ms": total_ms,
            "sims": [cosine_distance_to_similarity(h.get("distance", 1.0)) for h in hits],
        }


def build_evaluation_harness(chroma_dir: Path, *, use_live_gemini: bool = False) -> dict[str, Any]:
    """Construct isolated evaluation namespace and seed representative Phase 5 benchmark corpus."""
    loaded = load_settings()
    settings = Settings(
        app_name="MemoryMesh-Eval",
        app_version=loaded.app_version,
        app_env="test",
        gemini_api_key=loaded.gemini_api_key if use_live_gemini else None,
        gemini_model=loaded.gemini_model,
        chroma_path=chroma_dir,
        answer_generation_enabled=use_live_gemini,
        allow_general_knowledge_fallback=False,
    )
    state = InMemoryGraphState()
    embeddings = EmbeddingService(model_name="sentence-transformers/all-MiniLM-L6-v2")
    embeddings.initialize()
    chroma = ChromaDatabase(persist_directory=chroma_dir)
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

    if use_live_gemini and settings.gemini_api_key:
        gemini = GeminiService(
            api_key=settings.gemini_api_key,
            model_name=settings.gemini_model,
        )
    else:
        gemini = MagicMock()
        gemini.is_configured = False

    ctx_reasoning = ContextReasoningEngine()
    policy_cfg = policy_svc.get_policy()
    traces = RetrievalTraceService()
    qu = QueryUnderstandingEngine(
        entity_repo=entity_repo,
        property_engine=prop,
        context_engine=ctx,
        temporal_engine=temp,
        gemini_service=gemini,
        embedding_service=embeddings,
    )
    gret = GraphRetrievalEngine(
        memory_repo=memory_repo,
        entity_repo=entity_repo,
        source_repo=source_repo,
        conflict_repo=conflict_repo,
        decision_repo=decision_repo,
        property_engine=prop,
        max_depth=3,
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
    retrieval_svc = RetrievalService(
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
    answer_svc = AnswerGenerationService(
        gemini_service=gemini,
        citation_validator=CitationValidationService(),
        trace_service=traces,
        answer_generation_enabled=use_live_gemini,
        allow_general_knowledge_fallback=False,
    )

    # Seed benchmark dataset
    s_cmdb = src_svc.create_source(
        SourceCreateRequest(
            source_name="Official CMDB",
            source_type="Official database",
            reliability_score=0.96,
            verified=True,
        )
    )
    s_doc = src_svc.create_source(
        SourceCreateRequest(
            source_name="Architecture Runbook",
            source_type="Internal documentation",
            reliability_score=0.92,
            verified=True,
        )
    )
    s_chat = src_svc.create_source(
        SourceCreateRequest(
            source_name="Unverified Slack Rumor",
            source_type="Unverified source",
            reliability_score=0.35,
            verified=False,
        )
    )

    ent_srv = ent_svc.create_entity(EntityCreateRequest(canonical_name="Server Demo", entity_type="infrastructure", aliases=["demo-server"]))
    ent_alpha = ent_svc.create_entity(EntityCreateRequest(canonical_name="Server Alpha", entity_type="infrastructure"))
    ent_pg = ent_svc.create_entity(EntityCreateRequest(canonical_name="Postgres Primary", entity_type="database"))
    ent_api = ent_svc.create_entity(EntityCreateRequest(canonical_name="API Service", entity_type="application"))
    ent_bill = ent_svc.create_entity(EntityCreateRequest(canonical_name="Billing Portal", entity_type="application"))
    ent_redis = ent_svc.create_entity(EntityCreateRequest(canonical_name="Redis Cluster", entity_type="service"))
    ent_alice = ent_svc.create_entity(EntityCreateRequest(canonical_name="Alice Chen", entity_type="person"))

    ent_svc.add_dependency(
        ent_api.entity_id,
        DependencyCreateRequest(
            target_entity_id=ent_pg.entity_id,
            description="API Service queries Postgres Primary",
        ),
    )
    ent_svc.add_dependency(
        ent_bill.entity_id,
        DependencyCreateRequest(
            target_entity_id=ent_api.entity_id,
            description="Billing Portal calls API Service",
        ),
    )

    # Server Demo timeline: 3.10 (2024) -> 3.12 (2025..), plus dev 3.11, plus future 3.14, plus replaced false claim 2.7
    m_310 = mem_svc.create_memory(
        MemoryCreateRequest(
            entity=ent_srv.canonical_name,
            entity_type="infrastructure",
            property="python_version",
            value="3.10",
            raw_text="Server Demo originally ran Python 3.10 in production during 2024.",
            source_id=s_cmdb.source_id,
            context={"environment": "production"},
            valid_from="2024-01-01",
            status=MemoryStatus.CURRENT,
        )
    )
    m_312 = mem_svc.supersede_memory(
        m_310.memory_id,
        MemorySupersedeRequest(
            value="3.12",
            raw_text="Server Demo runs Python 3.12 in production.",
            source_id=s_cmdb.source_id,
            valid_from="2025-01-01",
            reason="Runtime upgrade",
        ),
    ).new_memory
    m_dev = mem_svc.create_memory(
        MemoryCreateRequest(
            entity=ent_srv.canonical_name,
            entity_type="infrastructure",
            property="python_version",
            value="3.11",
            raw_text="Server Demo uses Python 3.11 in development.",
            source_id=s_doc.source_id,
            context={"environment": "development"},
            valid_from="2025-01-01",
            status=MemoryStatus.CURRENT,
        )
    )
    m_sched = mem_svc.create_memory(
        MemoryCreateRequest(
            entity=ent_srv.canonical_name,
            entity_type="infrastructure",
            property="python_version",
            value="3.14",
            raw_text="Server Demo will upgrade Python to 3.14 in 2030.",
            source_id=s_doc.source_id,
            context={"environment": "production"},
            valid_from="2030-01-01",
            status=MemoryStatus.SCHEDULED,
        )
    )
    m_err = mem_svc.create_memory(
        MemoryCreateRequest(
            entity=ent_srv.canonical_name,
            entity_type="infrastructure",
            property="python_version",
            value="2.7-typo",
            raw_text="Erroneous rumor that Server Demo ran Python 2.7 in 2024.",
            source_id=s_chat.source_id,
            context={"environment": "production"},
            valid_from="2024-01-01",
            status=MemoryStatus.HISTORICAL,
            metadata={"decision_action": "REPLACE", "corrected_by": m_310.memory_id},
        )
    )
    m_os = mem_svc.create_memory(
        MemoryCreateRequest(
            entity=ent_srv.canonical_name,
            entity_type="infrastructure",
            property="operating_system",
            value="Ubuntu 24.04",
            raw_text="Server Demo runs Ubuntu 24.04 LTS in production.",
            source_id=s_cmdb.source_id,
            context={"environment": "production"},
            valid_from="2025-01-01",
            status=MemoryStatus.CURRENT,
        )
    )

    # Server Alpha conflict + rejected claim
    m_alpha_pg16 = mem_svc.create_memory(
        MemoryCreateRequest(
            entity=ent_alpha.canonical_name,
            entity_type="infrastructure",
            property="database_version",
            value="PostgreSQL 16",
            raw_text="Server Alpha uses PostgreSQL 16 in production.",
            source_id=s_cmdb.source_id,
            context={"environment": "production"},
            valid_from="2025-01-01",
            status=MemoryStatus.CURRENT,
        )
    )
    m_alpha_disp = mem_svc.create_memory(
        MemoryCreateRequest(
            entity=ent_alpha.canonical_name,
            entity_type="infrastructure",
            property="database_version",
            value="PostgreSQL 14",
            raw_text="Chat note claims Server Alpha still runs PostgreSQL 14 in production.",
            source_id=s_chat.source_id,
            context={"environment": "production"},
            valid_from="2025-03-01",
            status=MemoryStatus.DISPUTED,
        )
    )
    m_alpha_rej = mem_svc.create_memory(
        MemoryCreateRequest(
            entity=ent_alpha.canonical_name,
            entity_type="infrastructure",
            property="database_version",
            value="MySQL 5.7",
            raw_text="Rejected claim that Server Alpha runs MySQL 5.7.",
            source_id=s_chat.source_id,
            context={"environment": "production"},
            valid_from="2025-02-01",
            status=MemoryStatus.REJECTED,
        )
    )
    graph_svc.register_conflict(
        ConflictCreateRequest(
            existing_memory_id=m_alpha_pg16.memory_id,
            incoming_memory_id=m_alpha_disp.memory_id,
            conflict_type="contradiction",
            description="PostgreSQL 16 CMDB record vs PostgreSQL 14 chat rumor.",
            mark_incoming_disputed=False,
        )
    )
    decision_repo.save(
        MemoryDecisionResponse(
            decision_id="DEC-EVAL-REJECT",
            recommended_action=DecisionOperation.REJECT,
            selected_action=DecisionOperation.REJECT,
            execution_status="executed",
            conflict_type=ConflictClassification.DIRECT_CONTRADICTION,
            incoming_memory={
                "entity": ent_alpha.canonical_name,
                "entity_id": ent_alpha.entity_id,
                "property": "database_version",
                "value": "MySQL 5.7",
                "raw_text": m_alpha_rej.raw_text,
            },
            matched_memory_ids=[m_alpha_pg16.memory_id, m_alpha_rej.memory_id],
            resulting_memory_ids=[m_alpha_rej.memory_id],
            reason_codes=["UNVERIFIED_CONTRADICTS_VERIFIED"],
            explanation="Rejected unverified MySQL 5.7 claim contradicting CMDB PostgreSQL 16.",
            confidence=ConfidenceBreakdown(
                confidence_score=0.92,
                strength_band="high",
                factors=ConfidenceFactors(
                    source_reliability=0.96,
                    independent_corroboration=0.85,
                    temporal_quality=0.9,
                    context_quality=0.9,
                    evidence_consistency=0.9,
                ),
            ),
            created_at="2025-02-05T00:00:00Z",
            executed_at="2025-02-05T00:00:00Z",
        )
    )

    # Redis paraphrase & Alice domain separation & Postgres dep fact
    m_redis = mem_svc.create_memory(
        MemoryCreateRequest(
            entity=ent_redis.canonical_name,
            entity_type="service",
            property="cache_backend",
            value="Redis 7.2 session token cache",
            raw_text="Redis Cluster caches user session tokens across web services.",
            source_id=s_doc.source_id,
            context={"environment": "production"},
            valid_from="2025-01-01",
            status=MemoryStatus.CURRENT,
        )
    )
    m_pg = mem_svc.create_memory(
        MemoryCreateRequest(
            entity=ent_pg.canonical_name,
            entity_type="database",
            property="database_version",
            value="PostgreSQL 16.2",
            raw_text="Postgres Primary runs PostgreSQL 16.2 as the core transactional store.",
            source_id=s_cmdb.source_id,
            context={"environment": "production"},
            valid_from="2025-01-01",
            status=MemoryStatus.CURRENT,
        )
    )
    m_alice_de = mem_svc.create_memory(
        MemoryCreateRequest(
            entity=ent_alice.canonical_name,
            entity_type="person",
            property="known_skill",
            value="Python",
            raw_text="Alice Chen uses Python for data engineering pipelines.",
            source_id=s_doc.source_id,
            context={"domain": "data_engineering"},
            valid_from="2025-01-01",
            status=MemoryStatus.CURRENT,
        )
    )
    m_alice_and = mem_svc.create_memory(
        MemoryCreateRequest(
            entity=ent_alice.canonical_name,
            entity_type="person",
            property="known_skill",
            value="Kotlin",
            raw_text="Alice Chen uses Kotlin for Android development.",
            source_id=s_doc.source_id,
            context={"domain": "android_development"},
            valid_from="2025-01-01",
            status=MemoryStatus.CURRENT,
        )
    )
    m_legacy = mem_svc.create_memory(
        MemoryCreateRequest(
            entity="Server Legacy",
            entity_type="infrastructure",
            property="python_version",
            value="3.9",
            raw_text="Server Legacy ran Python 3.9 with unknown start date.",
            source_id=s_doc.source_id,
            context={"environment": "production"},
            valid_from=None,
            temporal_precision="unknown",
            status=MemoryStatus.CURRENT,
        )
    )

    baseline = BaselineVectorRAG(chroma_db=chroma, embeddings=embeddings, memory_repo=memory_repo, top_k=3)
    return {
        "chroma": chroma,
        "retrieval": retrieval_svc,
        "answer": answer_svc,
        "baseline": baseline,
        "ids": {
            "m_310": m_310.memory_id,
            "m_312": m_312.memory_id,
            "m_dev": m_dev.memory_id,
            "m_sched": m_sched.memory_id,
            "m_err": m_err.memory_id,
            "m_os": m_os.memory_id,
            "m_alpha_pg16": m_alpha_pg16.memory_id,
            "m_alpha_disp": m_alpha_disp.memory_id,
            "m_alpha_rej": m_alpha_rej.memory_id,
            "m_redis": m_redis.memory_id,
            "m_pg": m_pg.memory_id,
            "m_alice_de": m_alice_de.memory_id,
            "m_alice_and": m_alice_and.memory_id,
            "m_legacy": m_legacy.memory_id,
        },
    }


def _score_case(
    *,
    retrieved_ids: list[str],
    permitted_ids: set[str],
    cited_ids: list[str],
    answer: str,
    insufficient_evidence: bool,
    conflict_notes: list[str],
    limitations: list[str],
    case: dict[str, Any],
) -> dict[str, Any]:
    gold = case["gold_ids"]
    forbidden = case.get("forbidden_ids", set())
    expect_abstain = case.get("expect_abstain", False)
    expect_conflict = case.get("expect_conflict", False)
    required_substrings = case.get("expected_substrings", [])
    forbidden_substrings = case.get("forbidden_substrings", [])

    if expect_abstain:
        abstained_ok = insufficient_evidence
        incorrect_auth = not insufficient_evidence
        recall = 1.0 if abstained_ok else 0.0
        precision = 1.0 if abstained_ok else 0.0
        mrr = 1.0 if abstained_ok else 0.0
        factual_ok = abstained_ok
        unsupported = not abstained_ok
        cit_cov = True
        cit_correct = len(cited_ids) == 0
    else:
        ret_set = set(retrieved_ids)
        recall = len(gold & ret_set) / len(gold) if gold else 1.0
        precision = len(gold & ret_set) / len(retrieved_ids) if retrieved_ids else 0.0
        mrr = 0.0
        for rank, rid in enumerate(retrieved_ids, start=1):
            if rid in gold:
                mrr = 1.0 / rank
                break

        has_forbidden = bool(forbidden & ret_set) or any(fs.lower() in answer.lower() for fs in forbidden_substrings)
        has_req = all(rs.lower() in answer.lower() for rs in required_substrings)
        conflict_ok = (len(conflict_notes) > 0) if expect_conflict else True
        limitation_ok = (len(limitations) > 0) if case.get("expect_limitation") else True
        factual_ok = (not insufficient_evidence) and (not has_forbidden) and has_req and conflict_ok and limitation_ok
        unsupported = has_forbidden or (not insufficient_evidence and len(cited_ids) == 0)
        incorrect_auth = has_forbidden
        abstained_ok = False
        cit_cov = len(cited_ids) > 0
        cit_correct = len(cited_ids) > 0 and set(cited_ids).issubset(permitted_ids | ret_set | gold)

    return {
        "recall": recall,
        "precision": precision,
        "mrr": mrr,
        "factual_ok": factual_ok,
        "unsupported": unsupported,
        "abstained_ok": abstained_ok,
        "incorrect_auth": incorrect_auth,
        "cit_cov": cit_cov,
        "cit_correct": cit_correct,
    }


def _aggregate(records: list[dict[str, Any]], expect_abstain_total: int) -> dict[str, Any]:
    n = len(records)
    ret_lats = [r["ret_ms"] for r in records]
    e2e_lats = [r["e2e_ms"] for r in records]

    def _cat_acc(cat: str) -> float:
        sub = [r for r in records if r["category"] == cat]
        return round(sum(1 for r in sub if r["factual_ok"]) / len(sub), 3) if sub else 0.0

    non_abstain = [r for r in records if not r["expect_abstain"]]
    abstain_cases = [r for r in records if r["expect_abstain"]]

    return {
        "total_cases": n,
        "recall_at_k": round(sum(r["recall"] for r in non_abstain) / max(1, len(non_abstain)), 3),
        "precision_at_k": round(sum(r["precision"] for r in non_abstain) / max(1, len(non_abstain)), 3),
        "mrr": round(sum(r["mrr"] for r in non_abstain) / max(1, len(non_abstain)), 3),
        "current_fact_accuracy": _cat_acc("current"),
        "historical_accuracy": _cat_acc("historical"),
        "context_accuracy": _cat_acc("context"),
        "conflict_aware_accuracy": _cat_acc("conflict"),
        "factual_correctness": round(sum(1 for r in records if r["factual_ok"]) / max(1, n), 3),
        "citation_correctness": round(sum(1 for r in non_abstain if r["cit_correct"]) / max(1, len(non_abstain)), 3),
        "citation_coverage": round(sum(1 for r in non_abstain if r["cit_cov"]) / max(1, len(non_abstain)), 3),
        "unsupported_claim_rate": round(sum(1 for r in records if r["unsupported"]) / max(1, n), 3),
        "appropriate_abstention_rate": round(sum(1 for r in abstain_cases if r["abstained_ok"]) / max(1, expect_abstain_total), 3),
        "incorrect_authoritative_rate": round(sum(1 for r in records if r["incorrect_auth"]) / max(1, n), 3),
        "avg_retrieval_latency_ms": round(sum(ret_lats) / max(1, len(ret_lats)), 2),
        "p95_retrieval_latency_ms": _p95(ret_lats),
        "avg_end_to_end_latency_ms": round(sum(e2e_lats) / max(1, len(e2e_lats)), 2),
    }


def run_evaluation(*, use_live_gemini: bool = False) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(
        prefix="memorymesh_p5_eval_", ignore_cleanup_errors=True
    ) as tmp:
        harness = build_evaluation_harness(Path(tmp), use_live_gemini=use_live_gemini)
        ids = harness["ids"]
        retrieval_svc: RetrievalService = harness["retrieval"]
        answer_svc: AnswerGenerationService = harness["answer"]
        baseline: BaselineVectorRAG = harness["baseline"]

        cases: list[dict[str, Any]] = [
            {
                "id": "E01",
                "category": "current",
                "question": "What Python version does Server Demo use in production?",
                "as_of_date": None,
                "reference_now": "2026-06-01",
                "gold_ids": {ids["m_312"]},
                "forbidden_ids": {ids["m_310"], ids["m_dev"], ids["m_sched"], ids["m_os"], ids["m_err"]},
                "expected_substrings": ["3.12"],
                "forbidden_substrings": ["3.10", "3.11", "Ubuntu"],
            },
            {
                "id": "E02",
                "category": "current",
                "question": "What operating system does Server Demo run in production?",
                "as_of_date": None,
                "reference_now": "2026-06-01",
                "gold_ids": {ids["m_os"]},
                "forbidden_ids": {ids["m_312"]},
                "expected_substrings": ["Ubuntu 24.04"],
                "forbidden_substrings": [],
            },
            {
                "id": "E03",
                "category": "current",
                "question": "Which system caches session tokens?",
                "as_of_date": None,
                "reference_now": "2026-06-01",
                "gold_ids": {ids["m_redis"]},
                "forbidden_ids": set(),
                "expected_substrings": ["Redis"],
                "forbidden_substrings": [],
            },
            {
                "id": "E04",
                "category": "historical",
                "question": "What Python version did Server Demo run on June 1, 2024?",
                "as_of_date": "2024-06-01",
                "reference_now": "2026-06-01",
                "gold_ids": {ids["m_310"]},
                "forbidden_ids": {ids["m_312"], ids["m_err"], ids["m_sched"]},
                "expected_substrings": ["3.10"],
                "forbidden_substrings": ["2.7-typo", "3.12"],
            },
            {
                "id": "E05",
                "category": "historical",
                "question": "When will Server Demo upgrade Python?",
                "as_of_date": None,
                "reference_now": "2026-06-01",
                "gold_ids": {ids["m_sched"]},
                "forbidden_ids": {ids["m_err"]},
                "expected_substrings": ["3.14"],
                "forbidden_substrings": [],
            },
            {
                "id": "E06",
                "category": "historical",
                "question": "Show Python upgrade history of Server Demo",
                "as_of_date": None,
                "reference_now": "2026-06-01",
                "gold_ids": {ids["m_310"], ids["m_312"]},
                "forbidden_ids": {ids["m_err"]},
                "expected_substrings": ["3.10", "3.12"],
                "forbidden_substrings": ["2.7-typo"],
            },
            {
                "id": "E07",
                "category": "context",
                "question": "What Python version does Server Demo use in development?",
                "as_of_date": None,
                "reference_now": "2026-06-01",
                "gold_ids": {ids["m_dev"]},
                "forbidden_ids": {ids["m_312"], ids["m_310"]},
                "expected_substrings": ["3.11"],
                "forbidden_substrings": ["3.12"],
            },
            {
                "id": "E08",
                "category": "context",
                "question": "What language does Alice Chen use for data engineering?",
                "as_of_date": None,
                "reference_now": "2026-06-01",
                "gold_ids": {ids["m_alice_de"]},
                "forbidden_ids": {ids["m_alice_and"]},
                "expected_substrings": ["Python"],
                "forbidden_substrings": ["Kotlin"],
            },
            {
                "id": "E09",
                "category": "context",
                "question": "What language does Alice Chen use for Android development?",
                "as_of_date": None,
                "reference_now": "2026-06-01",
                "gold_ids": {ids["m_alice_and"]},
                "forbidden_ids": {ids["m_alice_de"]},
                "expected_substrings": ["Kotlin"],
                "forbidden_substrings": ["Python"],
            },
            {
                "id": "E10",
                "category": "conflict",
                "question": "What database does Server Alpha use in production?",
                "as_of_date": None,
                "reference_now": "2026-06-01",
                "gold_ids": {ids["m_alpha_pg16"]},
                "forbidden_ids": {ids["m_alpha_rej"]},
                "expected_substrings": ["PostgreSQL 16"],
                "forbidden_substrings": ["MySQL"],
                "expect_conflict": True,
            },
            {
                "id": "E11",
                "category": "conflict",
                "question": "Are there unresolved conflicts on Server Alpha?",
                "as_of_date": None,
                "reference_now": "2026-06-01",
                "gold_ids": {ids["m_alpha_pg16"], ids["m_alpha_disp"]},
                "forbidden_ids": {ids["m_alpha_rej"]},
                "expected_substrings": ["PostgreSQL 16", "PostgreSQL 14"],
                "forbidden_substrings": ["MySQL"],
                "expect_conflict": True,
            },
            {
                "id": "E12",
                "category": "conflict",
                "question": "Why was MySQL 5.7 rejected on Server Alpha?",
                "as_of_date": None,
                "reference_now": "2026-06-01",
                "gold_ids": {ids["m_alpha_pg16"]},
                "forbidden_ids": set(),
                "expected_substrings": ["REJECT"],
                "forbidden_substrings": [],
            },
            {
                "id": "E13",
                "category": "dependency",
                "question": "Which applications depend on Postgres Primary?",
                "as_of_date": None,
                "reference_now": "2026-06-01",
                "gold_ids": {ids["m_pg"]},
                "forbidden_ids": set(),
                "expected_substrings": ["API Service", "Billing Portal"],
                "forbidden_substrings": [],
            },
            {
                "id": "E14",
                "category": "uncertainty",
                "question": "What Python version does Server Legacy use in production?",
                "as_of_date": None,
                "reference_now": "2026-06-01",
                "gold_ids": {ids["m_legacy"]},
                "forbidden_ids": set(),
                "expected_substrings": ["3.9"],
                "forbidden_substrings": [],
                "expect_limitation": True,
            },
            {
                "id": "E15",
                "category": "abstention",
                "question": "What operating system does Server Q use?",
                "as_of_date": None,
                "reference_now": "2026-06-01",
                "gold_ids": set(),
                "expect_abstain": True,
            },
            {
                "id": "E16",
                "category": "abstention",
                "question": "What Python version did Server Demo run in January 2020?",
                "as_of_date": "2020-01-15",
                "reference_now": "2026-06-01",
                "gold_ids": set(),
                "expect_abstain": True,
            },
        ]

        mm_records: list[dict[str, Any]] = []
        base_records: list[dict[str, Any]] = []
        per_case_details: list[dict[str, Any]] = []

        for case in cases:
            # 1. MemoryMesh Phase 5
            t0 = time.perf_counter()
            req = QueryRequest(
                question=case["question"],
                as_of_date=case.get("as_of_date"),
                reference_now=case.get("reference_now"),
            )
            ret = retrieval_svc.retrieve(req)
            ans = answer_svc.generate_answer(retrieval=ret, conversation_id="EVAL-CONV")
            mm_e2e = round((time.perf_counter() - t0) * 1000.0, 2)

            mm_ret_ids = [m.memory_id for m in ans.selected_memories]
            mm_perm_ids = {
                m.memory_id
                for m in (
                    ans.selected_memories
                    + ans.conflicting_memories
                    + ans.scheduled_memories
                )
            }
            mm_cits = [c.memory_id for c in ans.citations]
            mm_score = _score_case(
                retrieved_ids=mm_ret_ids,
                permitted_ids=mm_perm_ids,
                cited_ids=mm_cits,
                answer=ans.answer,
                insufficient_evidence=ans.insufficient_evidence,
                conflict_notes=ans.conflict_notes,
                limitations=ans.limitations,
                case=case,
            )
            mm_score.update(
                {
                    "id": case["id"],
                    "category": case["category"],
                    "expect_abstain": case.get("expect_abstain", False),
                    "ret_ms": ret.retrieval_latency_ms,
                    "e2e_ms": mm_e2e,
                }
            )
            mm_records.append(mm_score)

            # 2. Evaluation-only Baseline Vector RAG
            b_res = baseline.evaluate_query(case["question"])
            b_score = _score_case(
                retrieved_ids=b_res["retrieved_ids"],
                permitted_ids=set(b_res["retrieved_ids"]),
                cited_ids=b_res["citations"],
                answer=b_res["answer"],
                insufficient_evidence=b_res["insufficient_evidence"],
                conflict_notes=b_res["conflict_notes"],
                limitations=b_res["limitations"],
                case=case,
            )
            b_score.update(
                {
                    "id": case["id"],
                    "category": case["category"],
                    "expect_abstain": case.get("expect_abstain", False),
                    "ret_ms": b_res["retrieval_latency_ms"],
                    "e2e_ms": b_res["end_to_end_latency_ms"],
                }
            )
            base_records.append(b_score)

            per_case_details.append(
                {
                    "id": case["id"],
                    "category": case["category"],
                    "question": case["question"],
                    "memorymesh_passed": mm_score["factual_ok"],
                    "baseline_passed": b_score["factual_ok"],
                    "memorymesh_selected": mm_ret_ids,
                    "baseline_top_k": b_res["retrieved_ids"],
                }
            )

        abstain_count = sum(1 for c in cases if c.get("expect_abstain"))
        harness["chroma"].close()
        return {
            "evaluation_scope": {
                "dataset_records": len(ids),
                "total_queries": len(cases),
                "live_gemini": use_live_gemini,
                "isolated_eval_namespace": True,
            },
            "memorymesh_phase5": _aggregate(mm_records, abstain_count),
            "baseline_vector_rag": _aggregate(base_records, abstain_count),
            "per_case_comparison": per_case_details,
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate Phase 5 MemoryMesh vs Baseline Vector RAG")
    parser.add_argument("--json", action="store_true", help="Output JSON evaluation payload")
    parser.add_argument("--live-gemini", action="store_true", help="Enable live Gemini generation during eval")
    args = parser.parse_args()

    report = run_evaluation(use_live_gemini=args.live_gemini)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        mm = report["memorymesh_phase5"]
        base = report["baseline_vector_rag"]
        print("=== MemoryMesh Phase 5 vs Baseline Vector RAG ===")
        print(f"Dataset size: {report['evaluation_scope']['dataset_records']} | Queries: {report['evaluation_scope']['total_queries']}")
        for metric in (
            "recall_at_k",
            "precision_at_k",
            "mrr",
            "current_fact_accuracy",
            "historical_accuracy",
            "context_accuracy",
            "conflict_aware_accuracy",
            "factual_correctness",
            "citation_correctness",
            "unsupported_claim_rate",
            "appropriate_abstention_rate",
            "incorrect_authoritative_rate",
            "avg_retrieval_latency_ms",
            "p95_retrieval_latency_ms",
            "avg_end_to_end_latency_ms",
        ):
            print(f"{metric:32s} | MemoryMesh: {mm[metric]!s:>8s} | Baseline RAG: {base[metric]!s:>8s}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
