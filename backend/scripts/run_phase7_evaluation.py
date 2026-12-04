"""Unified Phase 7 Master Evaluation Runner — orchestrates all benchmarks and writes evaluation/results/*."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from backend.scripts.evaluate_answers import run_answer_evaluation
from backend.scripts.evaluate_contradictions import run_contradiction_evaluation
from backend.scripts.evaluate_decisions import run_decision_evaluation, write_decision_outputs
from backend.scripts.evaluate_extraction import run_extraction_evaluation
from backend.scripts.evaluate_performance import run_performance_evaluation
from backend.scripts.evaluate_retrieval import run_retrieval_evaluation
from backend.scripts.evaluate_security import run_security_evaluation
from backend.scripts.phase7_common import RESULTS_DIR, collect_environment_metadata
from backend.utils.status_helpers import utc_now_iso


def run_all_phase7_evaluations(
    *,
    include_live_gemini: bool = False,
    out_dir: Path = RESULTS_DIR,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Extraction
    ext_res = run_extraction_evaluation(include_live_gemini=include_live_gemini)
    (out_dir / "extraction_metrics.json").write_text(json.dumps(ext_res, indent=2), encoding="utf-8")

    # 2. Contradiction & Duplicate Detection (220 cases)
    contra_res = run_contradiction_evaluation()
    (out_dir / "contradiction_metrics.json").write_text(json.dumps(contra_res, indent=2), encoding="utf-8")

    # 3. Decision Classification, State Integrity, Temporal, Context & Provenance (220 cases)
    dec_res = run_decision_evaluation()
    write_decision_outputs(dec_res, out_dir=out_dir)

    # 4. Retrieval + K={1,3,5,10} + 6-Config Ablation (120 questions)
    ret_res = run_retrieval_evaluation(include_ablation=True)
    (out_dir / "retrieval_metrics.json").write_text(json.dumps(ret_res, indent=2), encoding="utf-8")
    (out_dir / "ablation_metrics.json").write_text(
        json.dumps({"run_id": ret_res["run_id"], "executed_at": ret_res["executed_at"], "ablation_study": ret_res["ablation_study"]}, indent=2),
        encoding="utf-8",
    )

    # 5. Grounded QA + Citations + Baseline Vector RAG Comparison (120 deterministic + bounded live Gemini)
    ans_bundle = run_answer_evaluation(include_live_gemini=include_live_gemini)
    ans_res = ans_bundle["answer_metrics"]
    base_res = ans_bundle["baseline_comparison"]
    (out_dir / "answer_metrics.json").write_text(json.dumps(ans_res, indent=2), encoding="utf-8")
    (out_dir / "baseline_comparison.json").write_text(json.dumps(base_res, indent=2), encoding="utf-8")

    # 6. Performance, Cold/Warm, Scalability (100..2500) & Concurrent Load (1..20)
    perf_res = run_performance_evaluation()
    (out_dir / "performance_metrics.json").write_text(json.dumps(perf_res, indent=2), encoding="utf-8")

    # 7. Security & Isolation
    sec_res = run_security_evaluation()
    (out_dir / "security_results.json").write_text(json.dumps(sec_res, indent=2), encoding="utf-8")

    # 8. Aggregate failed_cases.csv across all pipelines
    all_failures: list[dict[str, Any]] = []
    for fc in contra_res.get("misclassified_cases", []):
        all_failures.append({
            "case_id": fc["case_id"],
            "pipeline": "contradiction",
            "split": fc["split"],
            "domain": fc["domain"],
            "category": fc["category"],
            "expected": f"{fc['expected_conflict_type']} ({fc['is_contradiction_positive']})",
            "predicted": f"{fc['predicted_conflict_type']} ({fc['predicted_contradiction']})",
            "identified_cause": fc["identified_cause"],
        })
    for fc in dec_res.get("failed_cases", []):
        all_failures.append({
            "case_id": fc["case_id"],
            "pipeline": "decision",
            "split": fc["split"],
            "domain": fc["domain"],
            "category": fc["category"],
            "expected": fc["expected_decision"],
            "predicted": fc["predicted_decision"],
            "identified_cause": fc.get("identified_cause", ""),
        })
    for fq in ret_res.get("failed_questions", []):
        all_failures.append({
            "case_id": fq["question_id"],
            "pipeline": "retrieval",
            "split": fq["split"],
            "domain": fq["domain"],
            "category": fq["category"],
            "expected": str(fq["expected_ids"]),
            "predicted": str(fq["selected_ids"]),
            "identified_cause": "Expected authoritative memory missing or excluded record selected",
        })
    for fa in ans_res.get("failed_cases", []):
        all_failures.append(fa)

    with (out_dir / "failed_cases.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=["case_id", "pipeline", "split", "domain", "category", "expected", "predicted", "identified_cause"],
        )
        writer.writeheader()
        for row in all_failures:
            writer.writerow(row)

    # 9. Unified phase7_summary.json
    summary = {
        "status": "evaluated",
        "phase": "phase7",
        "run_id": f"P7-SUM-{utc_now_iso()[:19]}",
        "executed_at": utc_now_iso(),
        "environment": collect_environment_metadata(),
        "dataset_scope": {
            "ingestion_cases": dec_res["dataset_size"],
            "retrieval_questions": ret_res["total_questions"],
            "security_cases": sec_res["total_cases"],
            "splits": {"dev": "60%", "validation": "20%", "held_out": "20%"},
        },
        "extraction": ext_res,
        "contradictions": contra_res,
        "decisions": dec_res,
        "retrieval": ret_res,
        "answers": ans_res,
        "baseline_comparison": base_res,
        "performance": perf_res,
        "security": sec_res,
        "failed_cases_summary": {
            "total_failed": len(all_failures),
            "cases": all_failures,
        },
    }
    (out_dir / "phase7_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Execute Complete Phase 7 Evaluation Pipeline")
    parser.add_argument("--live-gemini", action="store_true", help="Include bounded live Gemini extraction & comparative QA runs")
    parser.add_argument("--out-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()

    res = run_all_phase7_evaluations(include_live_gemini=args.live_gemini, out_dir=args.out_dir)
    print(json.dumps({
        "status": res["status"],
        "executed_at": res["executed_at"],
        "contradiction_f1": res["contradictions"]["overall"]["contradiction_binary_metrics"]["f1"],
        "decision_classification_accuracy": res["decisions"]["overall"]["decision_classification_accuracy"],
        "decision_state_accuracy": res["decisions"]["overall"]["decision_application_state_accuracy"],
        "held_out_decision_acc": res["decisions"]["by_split"]["held_out"]["decision_classification_accuracy"],
        "retrieval_accuracy": res["retrieval"]["overall_accuracy"],
        "retrieval_mrr": res["retrieval"]["mrr"],
        "qa_factual_correctness": res["answers"]["memorymesh_deterministic_metrics"]["factual_correctness"],
        "baseline_factual_correctness": res["baseline_comparison"]["deterministic_baseline_metrics"]["factual_correctness"],
        "security_pass_rate": res["security"]["pass_rate"],
        "total_failed_cases": res["failed_cases_summary"]["total_failed"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
