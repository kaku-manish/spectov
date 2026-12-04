"""Phase 7 Evaluation API & Export Integration Tests."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app
from backend.services.evaluation_service import EvaluationService


def test_evaluation_service_loads_phase7_and_exports_formats(tmp_path: Path) -> None:
    res_dir = tmp_path / "results"
    res_dir.mkdir(parents=True, exist_ok=True)
    fake_p7 = {
        "status": "evaluated",
        "executed_at": "2026-12-03T10:00:00Z",
        "environment": {"os": "Windows", "reasoning_policy_version": "1.0"},
        "dataset_scope": {"ingestion_cases": 220, "retrieval_questions": 120, "security_cases": 12},
        "contradictions": {"overall": {"contradiction_binary_metrics": {"precision": 0.95, "recall": 0.92, "f1": 0.93}, "duplicate_detection_metrics": {"f1": 0.94}}},
        "decisions": {
            "dataset_size": 220,
            "unsafe_replace_count": 0,
            "overall": {"decision_classification_accuracy": 0.91, "decision_application_state_accuracy": 0.98},
            "temporal_metrics": {"temporal_decision_accuracy": 0.95},
            "context_metrics": {"context_classification_accuracy": 0.94},
            "latency": {"mean_ms": 12.5},
        },
        "retrieval": {"corpus_memories": 350, "total_questions": 120, "mrr": 0.91, "latency": {"mean_ms": 8.4}},
        "answers": {"total_questions": 120, "memorymesh_deterministic_metrics": {"factual_correctness": 0.96, "citation_correctness": 0.97, "unsupported_claim_rate": 0.0}},
        "baseline_comparison": {
            "deterministic_baseline_metrics": {"factual_correctness": 0.45, "citation_correctness": 0.40},
            "comparison_table": [
                {"metric": "Factual Correctness (Overall)", "basic_rag": 0.45, "memorymesh": 0.96, "difference_pp": 51.0, "n": 120},
            ],
        },
        "failed_cases_summary": {"total_failed": 1, "cases": [{"case_id": "C-1", "pipeline": "decision", "split": "dev", "expected": "ADD", "predicted": "MERGE", "identified_cause": "test"}]},
    }
    (res_dir / "phase7_summary.json").write_text(json.dumps(fake_p7), encoding="utf-8")

    cfg = Settings(
        app_name="MemoryMesh",
        app_version="0.1.0",
        app_env="test",
        chroma_path=tmp_path / "chroma",
        answer_generation_enabled=False,
    )
    app = create_app(cfg)
    with TestClient(app) as client:
        # Inject Phase 7 results dir cleanly on app.state for API contract verification
        app.state.evaluation_service = EvaluationService(results_dir=res_dir)

        latest = client.get("/api/evaluation/latest")
        assert latest.status_code == 200
        body = latest.json()
        assert body["status"] == "evaluated"
        assert body["phase7"]["dataset_scope"]["ingestion_cases"] == 220

        exp_json = client.get("/api/evaluation/export?format=json")
        assert exp_json.status_code == 200
        assert "memorymesh_evaluation.json" in exp_json.headers.get("content-disposition", "")

        exp_csv = client.get("/api/evaluation/export?format=csv")
        assert exp_csv.status_code == 200
        assert "baseline_comparison" in exp_csv.text
        assert "failed_decision" in exp_csv.text

        exp_md = client.get("/api/evaluation/export?format=markdown")
        assert exp_md.status_code == 200
        assert "| Metric | Basic RAG | MemoryMesh |" in exp_md.text
