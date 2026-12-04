"""Phase 7 Contradiction & Duplicate Detection Evaluation across 220 multi-domain cases."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from backend.models.reasoning import ReasoningEvaluateRequest
from backend.scripts.phase7_common import (
    DATASET_DIR,
    RESULTS_DIR,
    binary_classification_metrics,
    build_isolated_stack,
    collect_environment_metadata,
    get_shared_embeddings,
    latency_stats,
    seed_initial_memory,
    seed_sources,
)
from backend.utils.status_helpers import utc_now_iso


def _summarize_split(rows: list[dict[str, Any]]) -> dict[str, Any]:
    tp = fp = fn = tn = 0
    dup_tp = dup_fp = dup_fn = dup_tn = 0
    exact_type_ok = 0
    for r in rows:
        exp_pos = bool(r["is_contradiction_positive"])
        pred_pos = bool(r["predicted_contradiction"])
        if exp_pos and pred_pos:
            tp += 1
        elif not exp_pos and pred_pos:
            fp += 1
        elif exp_pos and not pred_pos:
            fn += 1
        else:
            tn += 1

        exp_dup = r["expected_conflict_type"] == "SEMANTIC_DUPLICATE"
        pred_dup = r["predicted_conflict_type"] == "SEMANTIC_DUPLICATE"
        if exp_dup and pred_dup:
            dup_tp += 1
        elif not exp_dup and pred_dup:
            dup_fp += 1
        elif exp_dup and not pred_dup:
            dup_fn += 1
        else:
            dup_tn += 1

        if r["type_matched"]:
            exact_type_ok += 1

    return {
        "total_cases": len(rows),
        "conflict_type_exact_accuracy": round(exact_type_ok / len(rows), 4) if rows else None,
        "contradiction_binary_metrics": binary_classification_metrics(tp, fp, fn, tn),
        "duplicate_detection_metrics": binary_classification_metrics(dup_tp, dup_fp, dup_fn, dup_tn),
        "incorrect_merge_rate": round(dup_fp / len(rows), 4) if rows else 0.0,
    }


def run_contradiction_evaluation(dataset_path: Path | None = None) -> dict[str, Any]:
    ds_file = dataset_path or (DATASET_DIR / "ingestion_cases.json")
    payload = json.loads(ds_file.read_text(encoding="utf-8"))
    sources = payload["sources"]
    cases = payload["cases"]
    emb = get_shared_embeddings()

    eval_rows: list[dict[str, Any]] = []
    misclassified: list[dict[str, Any]] = []
    latencies: list[float] = []

    for c in cases:
        stack = build_isolated_stack(embedding_service=emb)
        try:
            seed_sources(stack, sources)
            for init_m in c.get("initial_memories", []):
                seed_initial_memory(stack, init_m, sources, index_in_vector=True)

            inc = c["incoming"]
            src_fx = sources[c["source_fixture"]]
            dec = stack["reasoning_service"].evaluate_claim(
                ReasoningEvaluateRequest(
                    entity=inc["entity"],
                    entity_type=inc.get("entity_type", "concept"),
                    property=inc["property"],
                    value=inc["value"],
                    previous_value=inc.get("previous_value"),
                    context=inc.get("context") or {},
                    raw_text=inc.get("raw_text") or "",
                    source_id=src_fx["source_id"],
                    event_time=inc.get("event_time"),
                    valid_from=inc.get("valid_from"),
                    valid_until=inc.get("valid_until"),
                    temporal_expression=inc.get("temporal_expression"),
                    temporal_precision=inc.get("temporal_precision") or "none",
                    assertion_type=inc.get("assertion_type") or "affirmed",
                    reference_now=c.get("reference_time"),
                ),
                persist_decision=False,
            )
            latencies.append(float(dec.reasoning_latency_ms))
            pred_type = dec.conflict_type.value
            pred_contra = bool(dec.contradiction_assessment and dec.contradiction_assessment.contradicts) or (
                pred_type in {"DIRECT_CONTRADICTION", "NEGATION_CONFLICT", "SOURCE_DISAGREEMENT"}
            )
            type_matched = pred_type == c["expected_conflict_type"]
            bin_matched = pred_contra == bool(c["is_contradiction_positive"])

            row = {
                "case_id": c["case_id"],
                "split": c["split"],
                "domain": c["domain"],
                "category": c["category"],
                "expected_conflict_type": c["expected_conflict_type"],
                "predicted_conflict_type": pred_type,
                "is_contradiction_positive": bool(c["is_contradiction_positive"]),
                "predicted_contradiction": pred_contra,
                "type_matched": type_matched,
                "binary_matched": bin_matched,
                "reason_codes": dec.reason_codes,
                "latency_ms": dec.reasoning_latency_ms,
            }
            eval_rows.append(row)
            if not (type_matched and bin_matched):
                misclassified.append({
                    **row,
                    "incoming_text": inc.get("raw_text"),
                    "identified_cause": f"Predicted {pred_type} (contradicts={pred_contra}) vs expected {c['expected_conflict_type']} ({c['is_contradiction_positive']})",
                })
        finally:
            stack["cleanup"]()

    by_split = {
        sp: _summarize_split([r for r in eval_rows if r["split"] == sp])
        for sp in ("dev", "validation", "held_out")
    }
    by_domain = {
        dom: _summarize_split([r for r in eval_rows if r["domain"] == dom])
        for dom in sorted({c["domain"] for c in cases})
    }

    return {
        "run_id": f"P7-CONTRA-{utc_now_iso()[:19]}",
        "executed_at": utc_now_iso(),
        "dataset_version": payload["dataset_version"],
        "dataset_size": len(cases),
        "environment": collect_environment_metadata(),
        "overall": _summarize_split(eval_rows),
        "by_split": by_split,
        "by_domain": by_domain,
        "latency": latency_stats(latencies),
        "misclassified_count": len(misclassified),
        "misclassified_cases": misclassified,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate Phase 7 Contradiction & Duplicate Detection")
    parser.add_argument("--out", type=Path, default=RESULTS_DIR / "contradiction_metrics.json")
    args = parser.parse_args()

    res = run_contradiction_evaluation()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps({"overall": res["overall"], "held_out": res["by_split"]["held_out"], "misclassified": res["misclassified_count"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
