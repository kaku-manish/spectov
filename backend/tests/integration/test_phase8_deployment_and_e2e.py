"""Phase 8 end-to-end deployment readiness, persistence/backup, all-8 operations, all-10 QA intents, and unseen Demo Lab tests."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from backend.config import Settings, load_settings
from backend.database.chroma_db import ChromaDatabase
from backend.database.neo4j_db import Neo4jDatabase
from backend.main import create_app
from backend.models.decision import DecisionApplyRequest, DecisionOperation
from backend.models.entity import DependencyCreateRequest, EntityCreateRequest
from backend.models.memory import MemoryStatus
from backend.models.query import QueryIntent, QueryRequest
from backend.models.reasoning import ReasoningEvaluateRequest
from backend.models.source import SourceCategory, SourceCreateRequest
from backend.models.status import ServiceStatusEnum
from backend.scripts.backup_restore import (
    DEFAULT_SAMPLE_PATH,
    export_state_backup,
    restore_to_isolated_storage,
    seed_isolated_from_sample,
    verify_graph_and_vector_integrity,
)
from backend.scripts.phase7_common import build_isolated_stack, get_shared_embeddings
from backend.services.gemini_service import GeminiService
from backend.utils.exceptions import ValidationDomainError


def test_live_services_gemini_chromadb_persistence_and_neo4j_status(tmp_path: Path) -> None:
    """Section 4 & 12: Verify real Settings, Gemini SDK connectivity (or safe degradation), Chroma persistence across restart, and Neo4j status safety."""
    cfg = load_settings()

    # 1. ChromaDB persistence + EmbeddingService across simulated restart
    chroma_dir = tmp_path / "persistent_chroma"
    emb = get_shared_embeddings()
    c1 = ChromaDatabase(persist_directory=chroma_dir)
    c1.initialize()
    try:
        st1 = c1.check_connection()
        assert st1.available is True
        vec = emb.embed_text("Payment Gateway uses Stripe SDK 12.1 in production.")
        assert len(vec) == 384
        c1.upsert_record(
            memory_id="MEM-P8-PERSIST-1",
            document="Payment Gateway uses Stripe SDK 12.1 in production.",
            embedding=vec,
            metadata={"entity": "Payment Gateway", "status": "current"},
        )
    finally:
        c1.close()

    # Restart ChromaDB on same directory
    c2 = ChromaDatabase(persist_directory=chroma_dir)
    c2.initialize()
    try:
        assert c2.ensure_collection().count() == 1
        hits = c2.query_similar(embedding=emb.embed_text("Stripe SDK Payment Gateway"), top_k=3)
        assert any(h["memory_id"] == "MEM-P8-PERSIST-1" for h in hits)
    finally:
        c2.close()

    # 2. Gemini API check (live if configured in backend/.env)
    gem = GeminiService(api_key=cfg.gemini_api_key, model_name=cfg.gemini_model)
    gem.initialize()
    gem_status = gem.check_connection()
    if cfg.gemini_api_key:
        assert gem_status.configured is True
        assert gem_status.status in {
            ServiceStatusEnum.CONNECTED,
            ServiceStatusEnum.ERROR,
            ServiceStatusEnum.DISCONNECTED,
        }
        assert cfg.gemini_api_key not in (gem_status.error or "")

    # 3. Neo4j status safety (returns clean status; never leaks credentials or host on failure)
    neo = Neo4jDatabase(
        uri=cfg.neo4j_uri,
        username=cfg.neo4j_username,
        password=cfg.neo4j_password,
        database=cfg.neo4j_database,
    )
    neo.initialize()
    try:
        nst = neo.check_connection()
        assert nst.service == "neo4j"
        if cfg.neo4j_password:
            assert cfg.neo4j_password not in (nst.error or "")
    finally:
        neo.close()


def test_backup_integrity_and_isolated_restore_protection(tmp_path: Path) -> None:
    """Section 12: Verify non-destructive backup export, isolated restore parity, and main-DB overwrite protection."""
    emb = get_shared_embeddings()
    stack = build_isolated_stack(embedding_service=emb)
    try:
        seed_isolated_from_sample(stack, sample_path=DEFAULT_SAMPLE_PATH)
        pre_integrity = verify_graph_and_vector_integrity(
            memory_repo=stack["memory_repo"],
            entity_repo=stack["entity_repo"],
            source_repo=stack["source_repo"],
            conflict_repo=stack["conflict_repo"],
            decision_repo=stack["decision_repo"],
            vector_service=stack["vector_service"],
            state=stack["state"],
        )
        assert pre_integrity["integrity_passed"] is True
        assert pre_integrity["counts"]["memories"] == 30
        assert pre_integrity["checks"]["historical_without_valid_until_ids"] == []

        backup_file = tmp_path / "phase8_snapshot.json"
        exported = export_state_backup(
            source_mode="phase8_isolated_test",
            memory_repo=stack["memory_repo"],
            entity_repo=stack["entity_repo"],
            source_repo=stack["source_repo"],
            conflict_repo=stack["conflict_repo"],
            decision_repo=stack["decision_repo"],
            vector_service=stack["vector_service"],
            state=stack["state"],
            output_path=backup_file,
        )
        assert exported["integrity_passed"] is True
        raw_backup = backup_file.read_text(encoding="utf-8")
        assert json.loads(raw_backup)["includes_credentials"] is False

        # Restore strictly into an isolated folder
        isolated_dir = tmp_path / "restored_isolated_chroma"
        restored = restore_to_isolated_storage(
            backup_path=backup_file,
            target_chroma_dir=isolated_dir,
            embedding_service=emb,
        )
        assert restored["restore_mode"] == "isolated"
        assert restored["count_parity_verified"] is True
        assert restored["integrity"]["integrity_passed"] is True
        assert restored["integrity"]["checks"]["vector_collection_stats"]["record_count"] == 29

        # Guardrail: refusing restore over configured primary CHROMA_PATH
        live_settings = load_settings()
        with pytest.raises(ValidationDomainError):
            restore_to_isolated_storage(
                backup_path=backup_file,
                target_chroma_dir=live_settings.chroma_path,
                embedding_service=emb,
            )
    finally:
        stack["cleanup"]()


def test_full_ingestion_all_8_operations_and_ask_all_10_categories() -> None:
    """Section 5 & 6: Exercise all 8 Phase 4 operations and all 10 Ask MemoryMesh QA categories without mutating memory."""
    emb = get_shared_embeddings()
    stack = build_isolated_stack(embedding_service=emb, use_live_gemini=False)
    try:
        src_svc = stack["source_service"]
        src_svc.create_source(
            SourceCreateRequest(
                source_id="SRC-P8-OFFICIAL",
                source_name="Primary CMDB Registry",
                source_type=SourceCategory.OFFICIAL_DATABASE,
                reliability_score=0.96,
                verified=True,
            )
        )
        src_svc.create_source(
            SourceCreateRequest(
                source_id="SRC-P8-DEPLOY",
                source_name="CI/CD Release Pipeline",
                source_type=SourceCategory.DEPLOYMENT_LOG,
                reliability_score=0.94,
                verified=True,
            )
        )
        src_svc.create_source(
            SourceCreateRequest(
                source_id="SRC-P8-UNVERIFIED",
                source_name="Anonymous Chat Rumor",
                source_type=SourceCategory.UNVERIFIED_SOURCE,
                reliability_score=0.25,
                verified=False,
            )
        )

        # Dependency topology: Checkout App -> Portal Service -> Billing Engine
        e_portal = stack["entity_service"].create_entity(
            EntityCreateRequest(canonical_name="Portal Service", entity_type="infrastructure")
        )
        e_checkout = stack["entity_service"].create_entity(
            EntityCreateRequest(canonical_name="Checkout App", entity_type="application")
        )
        stack["entity_service"].add_dependency(
            e_checkout.entity_id,
            DependencyCreateRequest(target_entity_id=e_portal.entity_id, description="Uses Portal Service API"),
        )

        reason = stack["reasoning_service"]
        resolve = stack["resolution_service"]

        def _apply_eval(req: ReasoningEvaluateRequest, *, confirm_replace: bool = False, override_action: DecisionOperation | None = None):
            dec = reason.evaluate_claim(req)
            res = resolve.apply_decision_object(
                dec,
                DecisionApplyRequest(
                    selected_action=override_action or dec.recommended_action,
                    confirm_replace=confirm_replace,
                    actor="phase8_verifier",
                    reason="Phase 8 end-to-end matrix check",
                ),
            )
            return dec, res

        # 1. ADD
        _, r_add = _apply_eval(
            ReasoningEvaluateRequest(
                entity="Portal Service",
                entity_type="infrastructure",
                property="python_version",
                value="3.10",
                source_id="SRC-P8-OFFICIAL",
                context={"environment": "production"},
                valid_from="2026-01-01",
                raw_text="Portal Service uses Python 3.10 in production from January 1, 2026.",
                reference_now="2026-12-01T10:00:00Z",
            )
        )
        assert r_add.applied_action == DecisionOperation.ADD
        conf_after_add = r_add.stored_memories[0].confidence

        # 2. MERGE (same source repeat must NOT inflate confidence artificially)
        _, r_merge = _apply_eval(
            ReasoningEvaluateRequest(
                entity="Portal Service",
                entity_type="infrastructure",
                property="python_version",
                value="3.10",
                source_id="SRC-P8-OFFICIAL",
                context={"environment": "production"},
                valid_from="2026-01-15",
                raw_text="Portal Service runs Python version 3.10 in production.",
                reference_now="2026-12-01T10:00:00Z",
            )
        )
        assert r_merge.applied_action == DecisionOperation.MERGE
        assert r_merge.stored_memories[0].confidence <= conf_after_add

        # 3. UPDATE (temporal migration preserves 3.10 as HISTORICAL)
        _, r_update = _apply_eval(
            ReasoningEvaluateRequest(
                entity="Portal Service",
                entity_type="infrastructure",
                property="python_version",
                value="3.12",
                source_id="SRC-P8-DEPLOY",
                context={"environment": "production"},
                valid_from="2026-06-01",
                event_type="migration",
                raw_text="Portal Service migrated from Python 3.10 to Python 3.12 in production on June 1, 2026.",
                reference_now="2026-12-01T10:00:00Z",
            )
        )
        assert r_update.applied_action == DecisionOperation.UPDATE
        assert r_update.superseded_memory is not None
        assert r_update.superseded_memory.status == MemoryStatus.HISTORICAL
        assert r_update.superseded_memory.valid_until == "2026-06-01"

        # 4. COEXIST (separate staging context active concurrently)
        _, r_coexist = _apply_eval(
            ReasoningEvaluateRequest(
                entity="Portal Service",
                entity_type="infrastructure",
                property="python_version",
                value="3.11",
                source_id="SRC-P8-OFFICIAL",
                context={"environment": "staging"},
                valid_from="2026-06-05",
                raw_text="Portal Service uses Python 3.11 in staging.",
                reference_now="2026-12-01T10:00:00Z",
            )
        )
        assert r_coexist.applied_action == DecisionOperation.COEXIST

        # 5. DISPUTE (conflicting claim must NOT silently replace current 3.12)
        d_dispute = reason.evaluate_claim(
            ReasoningEvaluateRequest(
                entity="Portal Service",
                entity_type="infrastructure",
                property="python_version",
                value="3.9",
                source_id="SRC-P8-UNVERIFIED",
                context={"environment": "production"},
                valid_from=None,
                raw_text="Heard Portal Service currently runs Python 3.9 in production.",
                reference_now="2026-12-01T10:00:00Z",
            )
        )
        assert d_dispute.recommended_action in {DecisionOperation.DISPUTE, DecisionOperation.REJECT}
        r_dispute = resolve.apply_decision_object(
            d_dispute,
            DecisionApplyRequest(selected_action=DecisionOperation.DISPUTE, actor="phase8_verifier", reason="Preserve conflict notice"),
        )
        assert r_dispute.applied_action == DecisionOperation.DISPUTE
        assert r_dispute.conflict_id is not None

        # 6. REJECT (explicit unverified low-confidence rejection)
        _, r_reject = _apply_eval(
            ReasoningEvaluateRequest(
                entity="Portal Service",
                entity_type="infrastructure",
                property="database_engine",
                value="SQLite",
                source_id="SRC-P8-UNVERIFIED",
                context={"environment": "production"},
                assertion_type="uncertain",
                raw_text="Maybe Portal Service uses SQLite in production?",
                reference_now="2026-12-01T10:00:00Z",
            ),
            override_action=DecisionOperation.REJECT,
        )
        assert r_reject.applied_action == DecisionOperation.REJECT
        assert r_reject.stored_memories[0].status == MemoryStatus.REJECTED

        # 7. FLAG (missing context / ambiguous target)
        d_flag, r_flag = _apply_eval(
            ReasoningEvaluateRequest(
                entity="Portal Service",
                entity_type="infrastructure",
                property="cache_backend",
                value="Redis 7",
                source_id="SRC-P8-OFFICIAL",
                context={},
                raw_text="Portal Service runs Redis 7.",
                reference_now="2026-12-01T10:00:00Z",
            ),
            override_action=DecisionOperation.FLAG,
        )
        assert r_flag.applied_action == DecisionOperation.FLAG
        assert r_flag.stored_memories[0].status == MemoryStatus.PENDING_REVIEW

        # 8. REPLACE (authorized factual correction archives erroneous record cleanly)
        _, _ = _apply_eval(
            ReasoningEvaluateRequest(
                entity="Portal Service",
                entity_type="infrastructure",
                property="region",
                value="us-east-99",
                source_id="SRC-P8-OFFICIAL",
                context={"environment": "production"},
                valid_from="2026-01-01",
                raw_text="Portal Service runs in region us-east-99 in production.",
                reference_now="2026-12-01T10:00:00Z",
            )
        )
        _, r_replace = _apply_eval(
            ReasoningEvaluateRequest(
                entity="Portal Service",
                entity_type="infrastructure",
                property="region",
                value="us-east-1",
                source_id="SRC-P8-OFFICIAL",
                context={"environment": "production"},
                valid_from="2026-01-01",
                event_type="correction",
                raw_text="Correction: earlier record 'us-east-99' was wrong; Portal Service is in us-east-1.",
                reference_now="2026-12-01T10:00:00Z",
            ),
            confirm_replace=True,
            override_action=DecisionOperation.REPLACE,
        )
        assert r_replace.applied_action == DecisionOperation.REPLACE
        assert r_replace.corrected_memory is not None
        assert r_replace.corrected_memory.status == MemoryStatus.ARCHIVED
        archived_id = r_replace.corrected_memory.memory_id
        assert archived_id not in stack["chroma"].list_all_records()

        # Verify authoritative 3.12 remained untouched by DISPUTE/REJECT
        all_portal, _ = stack["memory_repo"].list_memories(search="Portal Service", limit=50)
        prod_current_py = [
            m
            for m in all_portal
            if m.property == "python_version" and m.context.get("environment") == "production" and m.status == MemoryStatus.CURRENT
        ]
        assert len(prod_current_py) == 1
        assert prod_current_py[0].value == "3.12"
        assert len(stack["state"].events) >= 8

        # Section 6: Ask MemoryMesh across all 10 QA categories (read-only invariant)
        pre_qa_count = len(stack["state"].memories)
        ret_svc = stack["retrieval_service"]
        ans_svc = stack["answer_service"]
        conv_svc = stack["conversation_service"]
        conv = conv_svc.create_conversation(title="Phase 8 QA Verification")

        def _ask(question: str, *, as_of_date: str | None = None, cid: str | None = None):
            c_obj = conv_svc.get_conversation(cid) if cid else None
            ret = ret_svc.retrieve(
                QueryRequest(question=question, as_of_date=as_of_date, conversation_id=cid or conv.conversation_id),
                conversation=c_obj,
                allow_gemini_parser=False,
            )
            ans = ans_svc.generate_answer(retrieval=ret, conversation_id=cid or conv.conversation_id)
            if cid:
                conv_svc.record_qa_exchange(conversation_id=cid, question=question, response=ans)
            return ans

        # (1) Current fact
        a1 = _ask("Which Python version does Portal Service currently use in production?", cid=conv.conversation_id)
        assert "3.12" in a1.answer and len(a1.citations) >= 1
        # (2) Historical fact
        a2 = _ask("Which Python version did Portal Service use in February 2026?")
        assert "3.10" in a2.answer
        # (3) Context-specific (and 10: multi-turn follow-up!)
        a3 = _ask("What about in staging?", cid=conv.conversation_id)
        assert "3.11" in a3.answer
        assert a3.structured_query.parsed_from_conversation is True
        # (4) Contradictory claims disclosure
        a4 = _ask("Are there any conflicts for Portal Service python_version?")
        assert len(a4.conflicting_memories) >= 1 or len(a4.conflict_notes) >= 1
        # (5) Source provenance
        a5 = _ask("What source supports Portal Service python_version?")
        assert a5.structured_query.query_intent == QueryIntent.SOURCE_PROVENANCE
        assert any(c.source_name for c in a5.citations)
        # (6) Confidence explanation
        a6 = _ask("Why is Portal Service python_version confidence high?")
        assert a6.structured_query.query_intent == QueryIntent.CONFIDENCE_EXPLANATION
        assert len(a6.citations) >= 1
        # (7) Decision explanation
        a7 = _ask("Why was Portal Service python_version updated or decided?")
        assert a7.structured_query.query_intent == QueryIntent.DECISION_EXPLANATION
        assert len(a7.decision_explanations) >= 1
        # (8) Dependency impact
        a8 = _ask("What depends on Portal Service?")
        assert a8.structured_query.query_intent == QueryIntent.DEPENDENCY_IMPACT
        assert "Checkout App" in a8.answer or any("Checkout App" in str(p) for p in a8.dependency_paths)
        # (9) Unknown information -> strict abstention, zero fabrication
        a9 = _ask("What OS kernel version does Unknown Phantom Host X9 run?")
        assert a9.insufficient_evidence is True
        assert a9.answer_mode == "abstention"
        assert a9.citations == []

        # Read-only invariant: QA NEVER modifies stored factual memories
        assert len(stack["state"].memories) == pre_qa_count
    finally:
        stack["cleanup"]()


def test_section8_demo_lab_walkthrough_unseen_domains_and_isolation(tmp_path: Path) -> None:
    """Section 8: Full 8-step guided sequence + unseen multi-domain inputs + isolated reset."""
    settings = Settings(
        app_name="MemoryMesh",
        app_version="0.1.0",
        app_env="test",
        chroma_path=tmp_path / "primary_chroma",
        answer_generation_enabled=False,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        s1 = client.post("/api/demo/sessions", json={"label": "Phase 8 Demo Walkthrough"}).json()
        s2 = client.post("/api/demo/sessions", json={"label": "Isolated Control Session"}).json()
        sid1, sid2 = s1["session_id"], s2["session_id"]

        # Steps 1..8
        for step in s1["guided_steps"]:
            if step["step_type"] == "ingest":
                an = client.post(
                    f"/api/demo/sessions/{sid1}/analyze",
                    json={
                        "text": step["statement_or_question"],
                        "source_id": step["recommended_source_id"],
                        "effective_date": step.get("effective_date"),
                        "context": step.get("context") or {},
                        "step_number": step["step_number"],
                        "expected_action": step["expected_label"],
                    },
                )
                assert an.status_code == 200
                preview = an.json()["preview"]
                f = preview["extracted_facts"][0]
                d = preview["decisions"][0]
                cf = client.post(
                    f"/api/demo/sessions/{sid1}/confirm",
                    json={
                        "analysis_id": preview["analysis_id"],
                        "idempotency_key": f"p8-step-{step['step_number']}-{uuid4().hex[:6]}",
                        "source_id": step["recommended_source_id"],
                        "facts": [
                            {
                                "fact_id": f["fact_id"],
                                "entity": f["entity"],
                                "entity_type": f["entity_type"],
                                "property": f["property"],
                                "value": f["value"],
                                "previous_value": f.get("previous_value"),
                                "context": f.get("context") or step.get("context") or {},
                                "valid_from": f.get("valid_from") or step.get("effective_date"),
                                "assertion_type": f.get("assertion_type", "affirmed"),
                                "raw_text": f["raw_text"],
                                "status": "pending_review",
                                "apply_decision": True,
                                "decision_id": d["decision_id"],
                            }
                        ],
                        "relationships": preview.get("extracted_relationships", []),
                        "step_number": step["step_number"],
                        "expected_action": step["expected_label"],
                    },
                )
                assert cf.status_code == 200
                assert cf.json()["actual_actions"][0] == step["expected_label"]
            else:
                q = client.post(
                    f"/api/demo/sessions/{sid1}/ask",
                    json={
                        "question": step["statement_or_question"],
                        "step_number": step["step_number"],
                        "expected_answer": step["expected_label"],
                    },
                )
                assert q.status_code == 200
                ans = q.json()["answer_response"]
                expected_ver = step["expected_label"].split()[-1]
                assert expected_ver in ans["answer"]

        # Unseen multi-domain custom facts & questions (non-predefined!)
        custom_facts = [
            (
                "Cold Vault Zurich uses target_temperature -20C in warehouse.",
                "DEMO-SRC-CMDB",
                {"location": "warehouse"},
                "What target_temperature does Cold Vault Zurich use in warehouse?",
                "-20C",
            ),
            (
                "Dr. Priya Nair has specialization Pediatric Cardiology in clinic.",
                "DEMO-SRC-CMDB",
                {"department": "clinic"},
                "What specialization does Dr. Priya Nair have?",
                "Pediatric Cardiology",
            ),
        ]
        for text_stmt, src_id, ctx_obj, custom_q, expected_ans in custom_facts:
            ca = client.post(
                f"/api/demo/sessions/{sid1}/analyze",
                json={"text": text_stmt, "source_id": src_id, "context": ctx_obj},
            )
            assert ca.status_code == 200
            prev = ca.json()["preview"]
            f0 = prev["extracted_facts"][0]
            d0 = prev["decisions"][0]
            cc = client.post(
                f"/api/demo/sessions/{sid1}/confirm",
                json={
                    "analysis_id": prev["analysis_id"],
                    "idempotency_key": f"custom-{uuid4().hex[:8]}",
                    "source_id": src_id,
                    "facts": [
                        {
                            "fact_id": f0["fact_id"],
                            "entity": f0["entity"],
                            "entity_type": f0["entity_type"],
                            "property": f0["property"],
                            "value": f0["value"],
                            "context": f0.get("context") or ctx_obj,
                            "raw_text": f0["raw_text"],
                            "status": "pending_review",
                            "apply_decision": True,
                            "decision_id": d0["decision_id"],
                        }
                    ],
                },
            )
            assert cc.status_code == 200
            cq = client.post(f"/api/demo/sessions/{sid1}/ask", json={"question": custom_q})
            assert cq.status_code == 200
            assert expected_ans.lower() in cq.json()["answer_response"]["answer"].lower()

        # Session 2 stays strictly isolated (0 memories) and primary Chroma untouched
        s2_after = client.get(f"/api/demo/sessions/{sid2}").json()
        assert s2_after["counts"]["total_memories"] == 0
        assert app.state.chroma_db.ensure_collection().count() == 0

        # Reset Session 1 -> clears Session 1 completely
        reset_res = client.post(f"/api/demo/sessions/{sid1}/reset")
        assert reset_res.status_code == 200
        assert reset_res.json()["counts"]["total_memories"] == 0
