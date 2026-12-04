"""Phase 7 Held-Out Split Integrity & Quality Gate Regression Tests."""

from __future__ import annotations

import json

from backend.scripts.evaluate_answers import run_answer_evaluation
from backend.scripts.evaluate_contradictions import run_contradiction_evaluation
from backend.scripts.evaluate_decisions import run_decision_evaluation
from backend.scripts.evaluate_retrieval import run_retrieval_evaluation
from backend.scripts.phase7_common import DATASET_DIR


def test_dataset_splits_have_zero_family_or_entity_leakage() -> None:
    ing = json.loads((DATASET_DIR / "ingestion_cases.json").read_text(encoding="utf-8"))
    cases = ing["cases"]
    assert len(cases) == 220

    fam_by_split: dict[str, set[str]] = {"dev": set(), "validation": set(), "held_out": set()}
    ent_by_split: dict[str, set[str]] = {"dev": set(), "validation": set(), "held_out": set()}
    for c in cases:
        fam_by_split[c["split"]].add(c["family_id"])
        ent_by_split[c["split"]].add(c["incoming"]["entity"].lower())

    assert len(cases) == sum(len([c for c in cases if c["split"] == s]) for s in fam_by_split)
    assert not (fam_by_split["dev"] & fam_by_split["held_out"])
    assert not (fam_by_split["validation"] & fam_by_split["held_out"])
    assert not (ent_by_split["dev"] & ent_by_split["held_out"])
    assert not (ent_by_split["validation"] & ent_by_split["held_out"])

    ret = json.loads((DATASET_DIR / "retrieval_questions.json").read_text(encoding="utf-8"))
    qs = ret["questions"]
    assert len(qs) == 120
    q_fam: dict[str, set[str]] = {"dev": set(), "validation": set(), "held_out": set()}
    for q in qs:
        q_fam[q["split"]].add(q["family_id"])
    assert not (q_fam["dev"] & q_fam["held_out"])
    assert not (q_fam["validation"] & q_fam["held_out"])


def test_held_out_quality_gates_pass_without_unsafe_behavior() -> None:
    contra = run_contradiction_evaluation(DATASET_DIR / "ingestion_cases.json")
    assert contra["by_split"]["held_out"]["contradiction_binary_metrics"]["f1"] >= 0.85

    dec = run_decision_evaluation(DATASET_DIR / "ingestion_cases.json")
    assert dec["unsafe_replace_count"] == 0
    assert dec["by_split"]["held_out"]["decision_acceptable_accuracy"] >= 0.85
    assert dec["by_split"]["held_out"]["decision_application_state_accuracy"] >= 0.90

    ret = run_retrieval_evaluation(DATASET_DIR / "retrieval_questions.json", include_ablation=False)
    assert ret["by_split"]["held_out"]["accuracy"] >= 0.85
    assert ret["mrr"] >= 0.80

    ans = run_answer_evaluation(DATASET_DIR / "retrieval_questions.json", include_live_gemini=False)
    mm_metrics = ans["answer_metrics"]["memorymesh_deterministic_metrics"]
    base_metrics = ans["baseline_comparison"]["deterministic_baseline_metrics"]
    assert mm_metrics["zero_fabricated_citations_passed"] is True
    assert mm_metrics["factual_correctness"] > base_metrics["factual_correctness"]
    assert mm_metrics["incorrect_authoritative_rate"] <= 0.02
