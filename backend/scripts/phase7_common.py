"""Shared Phase 7 evaluation helpers, isolated stores, and hardware/environment introspection."""

from __future__ import annotations

import ctypes
import gc
import math
import os
from pathlib import Path
import platform
import subprocess
import tempfile
from typing import Any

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
from backend.models.memory import MemoryCreateRequest, MemoryStatus
from backend.models.source import SourceCreateRequest
from backend.services.answer_generation_service import AnswerGenerationService
from backend.services.citation_validation_service import CitationValidationService
from backend.services.context_assembly_service import ContextAssemblyService
from backend.services.conversation_service import ConversationService
from backend.services.decision_audit_service import DecisionAuditService
from backend.services.embedding_service import EmbeddingService
from backend.services.entity_service import EntityService
from backend.services.gemini_service import GeminiService
from backend.services.graph_service import GraphService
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
from backend.utils.status_helpers import utc_now_iso

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
EVAL_DIR = ROOT_DIR / "evaluation"
DATASET_DIR = EVAL_DIR / "datasets"
RESULTS_DIR = EVAL_DIR / "results"

_SHARED_EMBEDDINGS: EmbeddingService | None = None
_CLEANUP_COUNT: list[int] = [0]


def get_shared_embeddings() -> EmbeddingService:
    """Return process-wide warmed CPU SentenceTransformer encoder to keep multi-suite runs consistent."""
    global _SHARED_EMBEDDINGS
    if _SHARED_EMBEDDINGS is None:
        svc = EmbeddingService(model_name="sentence-transformers/all-MiniLM-L6-v2", device="cpu")
        svc.initialize()
        _SHARED_EMBEDDINGS = svc
    return _SHARED_EMBEDDINGS


def get_system_ram_gb() -> float | None:
    """Read physical system RAM on Windows without requiring third-party psutil."""
    try:
        class _MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        mem = _MEMORYSTATUSEX()
        mem.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))  # type: ignore[attr-defined]
        return round(mem.ullTotalPhys / (1024**3), 2)
    except Exception:
        return None


def get_process_rss_mb() -> float | None:
    """Measure current Python process RSS in MB on Windows if kernel32 psapi is present."""
    try:
        class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = _PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(_PROCESS_MEMORY_COUNTERS)
        hproc = ctypes.windll.kernel32.GetCurrentProcess()  # type: ignore[attr-defined]
        if ctypes.windll.psapi.GetProcessMemoryInfo(hproc, ctypes.byref(counters), counters.cb):  # type: ignore[attr-defined]
            return round(counters.WorkingSetSize / (1024**2), 2)
    except Exception:
        pass
    return None


def get_git_commit() -> str | None:
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            check=False,
        )
        out = (res.stdout or "").strip()
        return out or None
    except Exception:
        return None


def collect_environment_metadata(settings: Settings | None = None) -> dict[str, Any]:
    """Capture hardware, OS, git, model, and policy versions cleanly without exposing secrets."""
    cfg = settings or Settings(app_env="development")
    return {
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "python_version": platform.python_version(),
        "cpu": platform.processor() or platform.machine(),
        "cpu_cores": os.cpu_count(),
        "ram_gb": get_system_ram_gb(),
        "database_deployment_eval": "Isolated InMemoryGraphState + Temp ChromaDB PersistentClient",
        "primary_neo4j_status": "Disconnected (AuraDB DNS NXDOMAIN on a8592f19.databases.neo4j.io)",
        "embedding_model": cfg.embedding_model,
        "gemini_model": cfg.gemini_model,
        "reasoning_policy_version": cfg.reasoning_policy_version,
        "retrieval_policy_version": "1.0",
        "git_commit": get_git_commit(),
        "timestamp": utc_now_iso(),
    }


def latency_stats(values: list[float]) -> dict[str, Any]:
    if not values:
        return {"n": 0, "min_ms": 0.0, "mean_ms": 0.0, "median_ms": 0.0, "p95_ms": 0.0, "max_ms": 0.0}
    ordered = sorted(float(v) for v in values)
    n = len(ordered)
    mid = n // 2
    med = ordered[mid] if n % 2 == 1 else (ordered[mid - 1] + ordered[mid]) / 2.0
    p95_idx = min(n - 1, max(0, math.ceil(0.95 * n) - 1))
    return {
        "n": n,
        "min_ms": round(ordered[0], 3),
        "mean_ms": round(sum(ordered) / n, 3),
        "median_ms": round(med, 3),
        "p95_ms": round(ordered[p95_idx], 3),
        "max_ms": round(ordered[-1], 3),
    }


def binary_classification_metrics(tp: int, fp: int, fn: int, tn: int) -> dict[str, Any]:
    total = tp + fp + fn + tn
    precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else None
    recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else None
    f1 = (
        round(2 * precision * recall / (precision + recall), 4)
        if precision is not None and recall is not None and (precision + recall) > 0
        else None
    )
    accuracy = round((tp + tn) / total, 4) if total > 0 else None
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "total": total,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "accuracy": accuracy,
    }


def build_isolated_stack(
    *,
    settings: Settings | None = None,
    embedding_service: EmbeddingService | None = None,
    gemini_service: GeminiService | None = None,
    use_live_gemini: bool = False,
) -> dict[str, Any]:
    """Create a complete isolated MemoryMesh Phase 2-5 stack in a temp Chroma directory."""
    tmp_dir = tempfile.TemporaryDirectory(prefix="memorymesh_p7_eval_", ignore_cleanup_errors=True)
    cfg = settings or Settings(
        app_env="test",
        chroma_path=Path(tmp_dir.name),
        answer_generation_enabled=use_live_gemini,
        allow_general_knowledge_fallback=False,
    )
    emb = embedding_service or get_shared_embeddings()
    chroma = ChromaDatabase(persist_directory=Path(tmp_dir.name))
    chroma.initialize()

    state = InMemoryGraphState()
    entity_repo = FakeEntityRepository(state)
    source_repo = FakeSourceRepository(state)
    memory_repo = FakeMemoryRepository(state)
    conflict_repo = FakeConflictRepository(state)
    decision_repo = FakeDecisionRepository(state)
    graph_repo = FakeGraphRepository(state, memory_repo)

    audit = FakeAuditService(state)
    decision_audit = DecisionAuditService(audit_service=audit, neo4j_db=None)
    policy_svc = PolicyService(cfg)
    vector_svc = VectorIndexService(chroma, embedding_service=emb)
    prop_engine = PropertyNormalizationEngine()
    ctx_engine = ContextExtractionEngine()
    temp_engine = TemporalExtractionEngine(default_timezone=cfg.app_timezone)
    entity_svc = EntityService(entity_repo, audit_service=audit)
    source_svc = SourceService(source_repo, memory_repo=memory_repo)
    memory_svc = MemoryService(
        memory_repo=memory_repo,
        entity_service=entity_svc,
        source_service=source_svc,
        audit_service=audit,
        vector_service=vector_svc,
        property_engine=prop_engine,
    )
    graph_svc = GraphService(
        graph_repo=graph_repo,
        conflict_repo=conflict_repo,
        memory_repo=memory_repo,
        entity_repo=entity_repo,
        audit_service=audit,
        vector_service=vector_svc,
    )
    entity_resolver = EntityResolutionEngine(
        entity_repo=entity_repo,
        embedding_service=emb,
    )
    matching_engine = SemanticMatchingEngine(
        property_engine=prop_engine,
        context_engine=ctx_engine,
        related_threshold=cfg.semantic_related_threshold,
        strong_threshold=cfg.semantic_strong_threshold,
    )
    semantic_svc = SemanticSearchService(
        chroma_db=chroma,
        memory_repo=memory_repo,  # type: ignore[arg-type]
        embedding_service=emb,
        matching_engine=matching_engine,
        property_engine=prop_engine,
        context_engine=ctx_engine,
        default_top_k=cfg.semantic_top_k,
        related_threshold=cfg.semantic_related_threshold,
        strong_threshold=cfg.semantic_strong_threshold,
    )
    reasoning_svc = ReasoningService(
        policy_service=policy_svc,
        memory_repo=memory_repo,
        entity_repo=entity_repo,
        source_repo=source_repo,
        conflict_repo=conflict_repo,
        decision_repo=decision_repo,
        entity_resolver=entity_resolver,
        semantic_search_service=semantic_svc,
        property_engine=prop_engine,
        decision_audit_service=decision_audit,
    )
    resolution_svc = ResolutionService(
        memory_service=memory_svc,
        entity_service=entity_svc,
        source_service=source_svc,
        graph_service=graph_svc,
        memory_repo=memory_repo,
        conflict_repo=conflict_repo,
        decision_repo=decision_repo,
        reasoning_service=reasoning_svc,
        vector_service=vector_svc,
        audit_service=audit,
        decision_audit_service=decision_audit,
    )
    graph_svc.set_reasoning_service(reasoning_svc)

    ctx_reasoning = ContextReasoningEngine()
    policy_cfg = policy_svc.get_policy()
    traces = RetrievalTraceService()
    qu = QueryUnderstandingEngine(
        entity_repo=entity_repo,
        property_engine=prop_engine,
        context_engine=ctx_engine,
        temporal_engine=temp_engine,
        gemini_service=gemini_service if use_live_gemini else None,
        embedding_service=emb,
    )
    gret = GraphRetrievalEngine(
        memory_repo=memory_repo,
        entity_repo=entity_repo,
        source_repo=source_repo,
        conflict_repo=conflict_repo,
        decision_repo=decision_repo,
        property_engine=prop_engine,
        max_depth=3,
    )
    hret = HybridRetrievalEngine(
        graph_retrieval=gret,
        chroma_db=chroma,
        memory_repo=memory_repo,
        source_repo=source_repo,
        embedding_service=emb,
        property_engine=prop_engine,
        context_engine=ctx_engine,
    )
    ranking = MemoryRankingEngine(
        weights=RankingWeights(),
        property_engine=prop_engine,
        context_reasoning=ctx_reasoning,
        provenance_engine=ProvenanceReasoningEngine(policy_cfg),
        confidence_engine=ConfidenceScoringEngine(policy_config=policy_cfg, context_reasoning=ctx_reasoning),
    )
    retrieval_svc = RetrievalService(
        query_understanding=qu,
        hybrid_retrieval=hret,
        graph_retrieval=gret,
        temporal_filter=TemporalRetrievalFilter(temp_engine),
        context_filter=ContextRetrievalFilter(ctx_reasoning),
        conflict_filter=ConflictAwareRetrievalFilter(
            property_engine=prop_engine,
            context_reasoning=ctx_reasoning,
        ),
        ranking_engine=ranking,
        context_assembler=ContextAssemblyService(max_context_memories=10),
        trace_service=traces,
        policy_service=policy_svc,
        memory_repo=memory_repo,
        source_repo=source_repo,
        conflict_repo=conflict_repo,
        decision_repo=decision_repo,
        reasoning_service=reasoning_svc,
        property_engine=prop_engine,
        default_top_k=8,
    )
    answer_svc = AnswerGenerationService(
        gemini_service=gemini_service,
        citation_validator=CitationValidationService(),
        trace_service=traces,
        answer_generation_enabled=use_live_gemini,
        allow_general_knowledge_fallback=False,
    )

    def cleanup() -> None:
        try:
            chroma.close()
        except Exception:
            pass
        try:
            tmp_dir.cleanup()
        except Exception:
            pass
        _CLEANUP_COUNT[0] += 1
        if _CLEANUP_COUNT[0] % 50 == 0:
            gc.collect()

    return {
        "tmp_dir": tmp_dir,
        "cleanup": cleanup,
        "settings": cfg,
        "state": state,
        "chroma": chroma,
        "embeddings": emb,
        "prop_engine": prop_engine,
        "ctx_engine": ctx_engine,
        "temp_engine": temp_engine,
        "entity_repo": entity_repo,
        "source_repo": source_repo,
        "memory_repo": memory_repo,
        "conflict_repo": conflict_repo,
        "decision_repo": decision_repo,
        "graph_repo": graph_repo,
        "entity_service": entity_svc,
        "source_service": source_svc,
        "memory_service": memory_svc,
        "graph_service": graph_svc,
        "reasoning_service": reasoning_svc,
        "resolution_service": resolution_svc,
        "retrieval_service": retrieval_svc,
        "answer_service": answer_svc,
        "semantic_service": semantic_svc,
        "conversation_service": ConversationService(max_messages_per_conversation=12),
        "vector_service": vector_svc,
        "policy_service": policy_svc,
    }


def seed_sources(stack: dict[str, Any], source_fixtures: dict[str, dict[str, Any]]) -> None:
    for fx in source_fixtures.values():
        stack["source_service"].create_source(
            SourceCreateRequest(
                source_id=fx["source_id"],
                source_name=fx["source_name"],
                source_type=fx["source_type"],
                reliability_score=fx.get("reliability_score"),
                verified=bool(fx.get("verified", False)),
                description=f"Phase 7 fixture source ({fx['source_type']})",
            )
        )


def seed_initial_memory(
    stack: dict[str, Any],
    mem_spec: dict[str, Any],
    source_fixtures: dict[str, dict[str, Any]],
    *,
    index_in_vector: bool = True,
) -> str:
    fx = source_fixtures[mem_spec["source_fixture"]]
    created = stack["memory_service"].create_memory(
        MemoryCreateRequest(
            entity=mem_spec["entity"],
            entity_type=mem_spec.get("entity_type", "concept"),
            property=mem_spec["property"],
            value=mem_spec["value"],
            raw_text=mem_spec.get("raw_text") or f"{mem_spec['entity']} {mem_spec['property']} = {mem_spec['value']}",
            source_id=fx["source_id"],
            context=mem_spec.get("context") or {},
            valid_from=mem_spec.get("valid_from"),
            valid_until=mem_spec.get("valid_until"),
            status=MemoryStatus(mem_spec.get("status", "current")),
            confidence=fx.get("reliability_score"),
        )
    )
    if index_in_vector and created.status not in {MemoryStatus.ARCHIVED, MemoryStatus.REJECTED}:
        stack["vector_service"].index_memory_record(created, memory_repo=stack["memory_repo"])
    return created.memory_id
