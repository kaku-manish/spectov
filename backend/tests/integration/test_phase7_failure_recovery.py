"""Phase 7 Failure Injection, Recovery & Persistence After Restart Integration Tests."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.database.chroma_db import ChromaDatabase
from backend.engines.extraction import ExtractionEngine
from backend.main import create_app
from backend.models.memory import MemoryCreateRequest, MemoryStatus
from backend.models.query import QueryRequest
from backend.models.source import SourceCreateRequest
from backend.scripts.phase7_common import build_isolated_stack, get_shared_embeddings
from backend.services.answer_generation_service import AnswerGenerationService
from backend.services.citation_validation_service import CitationValidationService
from backend.services.embedding_service import EmbeddingService
from backend.services.gemini_service import GeminiService
from backend.utils.exceptions import ServiceUnavailableError, ValidationDomainError


def test_gemini_429_503_timeout_and_malformed_json_graceful_degradation() -> None:
    # 1. Quota 429 / Service 503 on ExtractionEngine -> sanitized error with zero key leakage
    gem_429 = GeminiService(api_key="SECRET-TEST-KEY-XYZ", model_name="gemini-3.5-flash-lite")
    gem_429._invoke_structured_generation = MagicMock(  # type: ignore[method-assign]
        side_effect=ServiceUnavailableError("Gemini API quota or rate limit exceeded (429).")
    )
    ext = ExtractionEngine(gemini_service=gem_429)
    with pytest.raises(ServiceUnavailableError) as exc_info:
        ext.extract("Gateway runs Python 3.12 in production.")
    assert "SECRET-TEST-KEY-XYZ" not in str(exc_info.value)

    # 2. Network timeout on Gemini -> clean ServiceUnavailableError
    gem_timeout = GeminiService(api_key="SECRET-TEST-KEY-XYZ", model_name="gemini-3.5-flash-lite")
    gem_timeout._invoke_structured_generation = MagicMock(  # type: ignore[method-assign]
        side_effect=httpx.ReadTimeout("Timed out")
    )
    with pytest.raises(ServiceUnavailableError):
        gem_timeout.extract_structured_json(system_instruction="sys", user_content="user", max_retries=0)

    # 3. Malformed JSON -> clean ValidationDomainError
    gem_bad_json = MagicMock(spec=GeminiService)
    gem_bad_json.is_configured = True
    gem_bad_json.extract_structured_json.return_value = "Here is text: {broken_json"
    ext_bad = ExtractionEngine(gemini_service=gem_bad_json)
    with pytest.raises(ValidationDomainError):
        ext_bad.extract("Gateway runs Python 3.12.")

    # 4. AnswerGeneration falls back deterministically when Gemini fails live generation
    emb = get_shared_embeddings()
    stack = build_isolated_stack(embedding_service=emb)
    try:
        stack["source_service"].create_source(
            SourceCreateRequest(source_id="SRC-F", source_name="CMDB", source_type="Official database", reliability_score=0.95, verified=True)
        )
        m = stack["memory_service"].create_memory(
            MemoryCreateRequest(
                entity="Orders Service",
                entity_type="infrastructure",
                property="python_version",
                value="3.12",
                context={"environment": "production"},
                raw_text="Orders Service uses Python 3.12 in production.",
                source_id="SRC-F",
                status=MemoryStatus.CURRENT,
            )
        )
        stack["vector_service"].index_memory_record(m, memory_repo=stack["memory_repo"])
        ret = stack["retrieval_service"].retrieve(
            QueryRequest(question="What python version does Orders Service use in production?"),
            allow_gemini_parser=False,
        )
        failing_gemini = MagicMock(spec=GeminiService)
        failing_gemini.is_configured = True
        failing_gemini.extract_structured_json.side_effect = ServiceUnavailableError("503 Service Unavailable")
        ans_svc = AnswerGenerationService(
            gemini_service=failing_gemini,
            citation_validator=CitationValidationService(),
            answer_generation_enabled=True,
            allow_general_knowledge_fallback=False,
        )
        ans = ans_svc.generate_answer(retrieval=ret, conversation_id="CNV-FALLBACK")
        assert ans.answer_mode == "deterministic_fallback"
        assert "3.12" in ans.answer
        assert any(c.memory_id == m.memory_id for c in ans.citations)
    finally:
        stack["cleanup"]()


def test_embedding_init_failure_and_chromadb_restart_persistence(tmp_path: Path) -> None:
    # 1. Invalid embedding model fails gracefully without unhandled exception
    bad_emb = EmbeddingService(model_name="nonexistent/invalid-model-does-not-exist", device="cpu")
    assert bad_emb.initialize() is False
    assert bad_emb.init_error is not None

    # 2. Persistent ChromaDB survives restart (new ChromaDatabase instance over same path)
    emb = get_shared_embeddings()
    chroma_dir = tmp_path / "persistent_chroma"
    db1 = ChromaDatabase(persist_directory=chroma_dir, expected_dimension=384)
    db1.initialize()
    vec = emb.embed_text("Auth Engine uses Redis Streams in production")
    db1.upsert_record(
        memory_id="MEM-PERSIST-001",
        embedding=vec,
        document="Auth Engine uses Redis Streams in production",
        metadata={"memory_id": "MEM-PERSIST-001", "entity_name": "Auth Engine", "status": "current"},
    )
    db1.close()

    # Re-open from disk cleanly
    db2 = ChromaDatabase(persist_directory=chroma_dir, expected_dimension=384)
    db2.initialize()
    rec = db2.get_record("MEM-PERSIST-001")
    assert rec is not None
    assert rec["metadata"]["entity_name"] == "Auth Engine"
    hits = db2.query_similar(embedding=emb.embed_text("What queue does Auth Engine use?"), top_k=3)
    assert len(hits) == 1 and hits[0]["memory_id"] == "MEM-PERSIST-001"
    db2.close()


def test_neo4j_unavailable_system_status_reports_safely(tmp_path: Path) -> None:
    settings = Settings(
        app_name="MemoryMesh",
        app_version="0.1.0",
        app_env="test",
        gemini_api_key="DUMMY-GEMINI-KEY",
        neo4j_uri="neo4j+s://unreachable.invalid:7687",
        neo4j_password="DUMMY-NEO4J-PASSWORD",
        chroma_path=tmp_path / "chroma",
        answer_generation_enabled=False,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        assert "DUMMY-GEMINI-KEY" not in res.text
        assert "DUMMY-NEO4J-PASSWORD" not in res.text
