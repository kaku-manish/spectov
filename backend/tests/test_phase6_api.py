"""Phase 6 API verification tests for runtime settings, filtered decisions, evaluations, and isolated Live Demo Lab."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app
from backend.models.confidence import ConfidenceBreakdown, ConfidenceFactors
from backend.models.decision import DecisionOperation, MemoryDecisionResponse
from backend.models.reasoning import ConflictClassification


def _create_test_settings(tmp_path: Path) -> Settings:
    return Settings(
        app_name="MemoryMesh",
        app_version="0.1.0",
        app_env="test",
        gemini_api_key=None,
        gemini_model="gemini-3.5-flash-lite",
        neo4j_uri=None,
        neo4j_username="neo4j",
        neo4j_password=None,
        chroma_path=tmp_path / "primary_chroma",
        answer_generation_enabled=False,
    )


def test_runtime_settings_excludes_secrets(tmp_path: Path) -> None:
    settings = Settings(
        app_name="MemoryMesh",
        app_version="0.1.0",
        app_env="test",
        gemini_api_key="SECRET-GEMINI-KEY-DO-NOT-LEAK",
        neo4j_uri="neo4j+s://secret-host.databases.neo4j.io",
        neo4j_password="SECRET-NEO4J-PASSWORD",
        chroma_path=tmp_path / "chroma",
    )
    app = create_app(settings)
    with TestClient(app) as client:
        res = client.get("/api/settings/runtime")
        assert res.status_code == 200
        body = res.json()
        raw = res.text
        assert "SECRET-GEMINI-KEY-DO-NOT-LEAK" not in raw
        assert "SECRET-NEO4J-PASSWORD" not in raw
        assert "secret-host.databases.neo4j.io" not in raw
        assert body["gemini_configured"] is True
        assert body["neo4j_configured"] is True
        assert body["gemini_model"] == "gemini-3.5-flash-lite"
        assert "reasoning_policy" in body
        assert "retrieval_policy" in body


def test_evaluation_not_evaluated_then_real_run(tmp_path: Path) -> None:
    app = create_app(_create_test_settings(tmp_path))
    with TestClient(app) as client:
        before = client.get("/api/evaluation/latest")
        assert before.status_code == 200
        before_json = before.json()
        assert before_json["status"] == "not_evaluated"
        assert before_json["phase4"] is None
        assert before_json["phase5"] is None

        run_res = client.post("/api/evaluation/run")
        assert run_res.status_code == 200
        run_json = run_res.json()
        assert run_json["status"] == "evaluated"
        assert run_json["executed_at"] is not None
        assert run_json["phase4"]["total_scenarios"] == 18
        assert run_json["phase5"]["evaluation_scope"]["total_queries"] == 16
        assert "memorymesh_phase5" in run_json["phase5"]
        assert "baseline_vector_rag" in run_json["phase5"]

        after = client.get("/api/evaluation/latest")
        assert after.status_code == 200
        assert after.json()["status"] == "evaluated"
        assert after.json()["phase5"]["memorymesh_phase5"]["factual_correctness"] >= 0.0


def test_decisions_extended_filters(tmp_path: Path) -> None:
    app = create_app(_create_test_settings(tmp_path))
    sample_decisions = [
        MemoryDecisionResponse(
            decision_id="DEC-FILTER-1",
            recommended_action=DecisionOperation.UPDATE,
            selected_action=DecisionOperation.UPDATE,
            conflict_type=ConflictClassification.TEMPORAL_UPDATE,
            execution_status="applied",
            explanation="Server Alpha upgraded Python 3.10 to 3.12.",
            incoming_memory={"entity": "Server Alpha", "property": "python_version", "value": "3.12"},
            confidence=ConfidenceBreakdown(
                confidence_score=0.9,
                strength_band="high",
                factors=ConfidenceFactors(
                    source_reliability=0.9,
                    independent_corroboration=0.8,
                    temporal_quality=0.9,
                    context_quality=0.9,
                    evidence_consistency=1.0,
                ),
            ),
            created_at="2026-06-01T10:00:00Z",
        ),
        MemoryDecisionResponse(
            decision_id="DEC-FILTER-2",
            recommended_action=DecisionOperation.DISPUTE,
            selected_action=DecisionOperation.DISPUTE,
            conflict_type=ConflictClassification.DIRECT_CONTRADICTION,
            execution_status="applied",
            explanation="Service Beta database claim contradicted production registry.",
            incoming_memory={"entity": "Service Beta", "property": "database_version", "value": "PostgreSQL 14"},
            confidence=ConfidenceBreakdown(
                confidence_score=0.45,
                strength_band="medium",
                factors=ConfidenceFactors(
                    source_reliability=0.4,
                    independent_corroboration=0.3,
                    temporal_quality=0.6,
                    context_quality=0.5,
                    evidence_consistency=0.4,
                ),
            ),
            created_at="2026-07-15T12:00:00Z",
        ),
    ]

    class _StubDecisionRepo:
        def list_decisions(self, *, action=None, execution_status=None, limit=50, offset=0):
            rows = list(sample_decisions)
            if action:
                rows = [r for r in rows if r.recommended_action.value == action]
            if execution_status:
                rows = [r for r in rows if r.execution_status == execution_status]
            return rows[offset : offset + limit], len(rows)

    with TestClient(app) as client:
        app.state.reasoning_service._decision_repo = _StubDecisionRepo()
        by_entity = client.get("/api/decisions", params={"entity": "Server Alpha"}).json()
        assert by_entity["total"] == 1
        assert by_entity["items"][0]["decision_id"] == "DEC-FILTER-1"

        by_conflict = client.get(
            "/api/decisions", params={"conflict_type": "DIRECT_CONTRADICTION"}
        ).json()
        assert by_conflict["total"] == 1
        assert by_conflict["items"][0]["decision_id"] == "DEC-FILTER-2"

        by_date = client.get(
            "/api/decisions", params={"date_from": "2026-07-01", "date_to": "2026-07-31"}
        ).json()
        assert by_date["total"] == 1
        assert by_date["items"][0]["decision_id"] == "DEC-FILTER-2"


def test_live_demo_lab_guided_workflow_and_strict_isolation(tmp_path: Path) -> None:
    app = create_app(_create_test_settings(tmp_path))
    with TestClient(app) as client:
        primary_before = app.state.chroma_db.ensure_collection().count()
        assert primary_before == 0

        # Create isolated demo session
        s_res = client.post("/api/demo/sessions", json={"label": "Hackathon Guided Walkthrough"})
        assert s_res.status_code == 201
        session = s_res.json()
        sid = session["session_id"]
        assert session["isolated_namespace"] is True
        assert session["primary_db_untouched"] is True
        assert len(session["guided_steps"]) == 8
        assert len(session["sources"]) == 4
        assert session["counts"]["total_memories"] == 0

        # Execute all 8 guided steps using actual Phase 3/4/5 services inside the isolated namespace
        for step in session["guided_steps"]:
            if step["step_type"] == "ingest":
                an_res = client.post(
                    f"/api/demo/sessions/{sid}/analyze",
                    json={
                        "text": step["statement_or_question"],
                        "source_id": step["recommended_source_id"],
                        "effective_date": step.get("effective_date"),
                        "context": step.get("context") or {},
                        "step_number": step["step_number"],
                        "expected_action": step["expected_label"],
                    },
                )
                assert an_res.status_code == 200
                preview = an_res.json()["preview"]
                assert len(preview["extracted_facts"]) >= 1
                fact = preview["extracted_facts"][0]
                decisions = preview.get("decisions", [])
                decision_id = decisions[0]["decision_id"] if decisions else None

                cf_res = client.post(
                    f"/api/demo/sessions/{sid}/confirm",
                    json={
                        "analysis_id": preview["analysis_id"],
                        "idempotency_key": f"demo-step-{step['step_number']}",
                        "source_id": step["recommended_source_id"],
                        "facts": [
                            {
                                "fact_id": fact["fact_id"],
                                "entity": fact["entity"],
                                "entity_type": fact["entity_type"],
                                "property": fact["property"],
                                "value": fact["value"],
                                "previous_value": fact.get("previous_value"),
                                "context": fact.get("context") or step.get("context") or {},
                                "valid_from": fact.get("valid_from") or step.get("effective_date"),
                                "temporal_expression": fact.get("temporal_expression"),
                                "temporal_precision": fact.get("temporal_precision"),
                                "assertion_type": fact.get("assertion_type", "affirmed"),
                                "raw_text": fact["raw_text"],
                                "status": "pending_review",
                                "apply_decision": True,
                                "decision_id": decision_id,
                            }
                        ],
                        "relationships": preview.get("extracted_relationships", []),
                        "step_number": step["step_number"],
                        "expected_action": step["expected_label"],
                    },
                )
                assert cf_res.status_code == 200, cf_res.text
            else:
                ask_res = client.post(
                    f"/api/demo/sessions/{sid}/ask",
                    json={
                        "question": step["statement_or_question"],
                        "context_override": step.get("context") or None,
                        "step_number": step["step_number"],
                        "expected_answer": step["expected_label"],
                    },
                )
                assert ask_res.status_code == 200, ask_res.text
                ans = ask_res.json()["answer_response"]
                assert len(ans["selected_memories"]) >= 1
                assert len(ans["citations"]) >= 1
                assert step["expected_label"].replace("Python ", "") in ans["answer"]

        # Verify session snapshot reflects decisions, conflicts, historical supersedes, and context separation
        snap = client.get(f"/api/demo/sessions/{sid}").json()
        assert snap["counts"]["total_memories"] >= 3
        assert snap["counts"]["historical_memories"] >= 1
        assert snap["counts"]["open_conflicts"] >= 1
        assert snap["counts"]["total_decisions"] >= 5
        assert len(snap["decisions"]) >= 5
        assert len(snap["step_history"]) == 13  # 5 analyze + 5 confirm + 3 ask

        # Ensure primary ChromaDB was completely untouched by the demo workflow
        assert app.state.chroma_db.ensure_collection().count() == primary_before

        # Reset ONLY the demo session and verify clean state
        reset_res = client.post(f"/api/demo/sessions/{sid}/reset")
        assert reset_res.status_code == 200
        reset_snap = reset_res.json()
        assert reset_snap["counts"]["total_memories"] == 0
        assert len(reset_snap["sources"]) == 4
        assert reset_snap["conflicts"] == []
        assert app.state.chroma_db.ensure_collection().count() == primary_before
