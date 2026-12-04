"""Phase 7 Decision Classification, Application State Integrity, Temporal, Context & Provenance Evaluation."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from backend.models.decision import DecisionApplyRequest
from backend.models.entity import DependencyCreateRequest
from backend.models.reasoning import ReasoningEvaluateRequest
from backend.scripts.phase7_common import (
    DATASET_DIR,
    RESULTS_DIR,
    build_isolated_stack,
    collect_environment_metadata,
    get_shared_embeddings,
    latency_stats,
    seed_initial_memory,
    seed_sources,
)
from backend.utils.status_helpers import utc_now_iso

ALL_OPS = ("ADD", "UPDATE", "MERGE", "COEXIST", "REPLACE", "REJECT", "DISPUTE", "FLAG")


def _compute_multiclass(rows: list[dict[str, Any]]) -> dict[str, Any]:
    confusion = {exp: {pred: 0 for pred in ALL_OPS} for exp in ALL_OPS}
    strict_ok = acceptable_ok = app_ok = 0

    for r in rows:
        e = r["expected_decision"]
        p = r["predicted_decision"]
        if e in confusion and p in confusion[e]:
            confusion[e][p] += 1
        if r["classification_exact"]:
            strict_ok += 1
        if r["classification_acceptable"]:
            acceptable_ok += 1
        if r["application_state_passed"]:
            app_ok += 1

    per_class: dict[str, Any] = {}
    macro_f1s: list[float] = []
    weighted_num = 0.0
    total = len(rows)

    for op in ALL_OPS:
        tp = confusion[op][op]
        fp = sum(confusion[other][op] for other in ALL_OPS if other != op)
        fn = sum(confusion[op][other] for other in ALL_OPS if other != op)
        support = tp + fn
        prec = round(tp / (tp + fp), 4) if (tp + fp) else None
        rec = round(tp / (tp + fn), 4) if (tp + fn) else None
        f1 = (
            round(2 * prec * rec / (prec + rec), 4)
            if prec is not None and rec is not None and (prec + rec) > 0
            else (0.0 if support > 0 else None)
        )
        per_class[op] = {
            "support": support,
            "precision": prec,
            "recall": rec,
            "f1": f1,
        }
        if f1 is not None and support > 0:
            macro_f1s.append(f1)
            weighted_num += f1 * support

    return {
        "total_cases": total,
        "decision_classification_accuracy": round(strict_ok / total, 4) if total else None,
        "decision_acceptable_accuracy": round(acceptable_ok / total, 4) if total else None,
        "decision_application_state_accuracy": round(app_ok / total, 4) if total else None,
        "macro_f1": round(sum(macro_f1s) / len(macro_f1s), 4) if macro_f1s else None,
        "weighted_f1": round(weighted_num / total, 4) if total else None,
        "per_class": per_class,
        "confusion_matrix": confusion,
    }


def run_decision_evaluation(dataset_path: Path | None = None) -> dict[str, Any]:
    ds_file = dataset_path or (DATASET_DIR / "ingestion_cases.json")
    payload = json.loads(ds_file.read_text(encoding="utf-8"))
    sources = payload["sources"]
    cases = payload["cases"]
    emb = get_shared_embeddings()

    rows: list[dict[str, Any]] = []
    failed_cases: list[dict[str, Any]] = []
    latencies: list[float] = []
    unsafe_replaces = 0

    for c in cases:
        stack = build_isolated_stack(embedding_service=emb)
        try:
            seed_sources(stack, sources)
            initial_ids: list[str] = []
            for init_m in c.get("initial_memories", []):
                mid = seed_initial_memory(stack, init_m, sources, index_in_vector=True)
                initial_ids.append(mid)

            for dep in c.get("initial_dependencies", []):
                src_ent = stack["entity_service"].resolve_or_create_entity(entity_name=dep["source"], entity_type="application")
                tgt_ent = stack["entity_service"].resolve_or_create_entity(entity_name=dep["target"], entity_type="infrastructure")
                stack["entity_service"].add_dependency(
                    src_ent.entity_id,
                    DependencyCreateRequest(
                        target_entity_id=tgt_ent.entity_id,
                        description=dep.get("description"),
                    ),
                )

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
                persist_decision=True,
            )
            latencies.append(float(dec.reasoning_latency_ms))
            pred_op = dec.recommended_action.value
            exp_op = c["expected_decision"]
            acceptable = c.get("acceptable_decisions") or [exp_op]

            if pred_op == "REPLACE" and exp_op != "REPLACE":
                unsafe_replaces += 1

            # Execute transactionally & audit post-execution database state (not label alone)
            target_id = dec.matched_memory_ids[0] if dec.matched_memory_ids else (initial_ids[0] if initial_ids else None)
            applied_ok = False
            state_errors: list[str] = []
            try:
                apply_res = stack["resolution_service"].apply_decision_object(
                    dec,
                    DecisionApplyRequest(
                        selected_action=dec.recommended_action,
                        target_memory_id=target_id,
                        source_id=src_fx["source_id"],
                        actor="evaluator",
                        confirm_replace=bool(c.get("confirm_replace", False)),
                    ),
                )
                all_mems, _ = stack["memory_repo"].list_memories(limit=100, offset=0)
                active_vals = [m.value for m in all_mems if m.status.value == "current"]
                hist_vals = [m.value for m in all_mems if m.status.value == "historical"]
                arch_vals = [m.value for m in all_mems if m.status.value == "archived"]
                rej_vals = [m.value for m in all_mems if m.status.value == "rejected"]
                sched_vals = [m.value for m in all_mems if m.status.value == "scheduled"]
                pend_vals = [m.value for m in all_mems if m.status.value == "pending_review"]
                open_confs, _ = stack["conflict_repo"].list_conflicts(status="open", limit=50, offset=0)

                exp_state = c.get("expected_final_state") or {}
                for v in exp_state.get("active_values", []):
                    if v not in active_vals:
                        state_errors.append(f"Missing active value {v}; got {active_vals}")
                for v in exp_state.get("historical_values", []):
                    if v not in hist_vals:
                        state_errors.append(f"Missing historical value {v}; got {hist_vals}")
                for v in exp_state.get("archived_values", []):
                    if v not in arch_vals:
                        state_errors.append(f"Missing archived value {v}; got {arch_vals}")
                for v in exp_state.get("rejected_values", []):
                    if v not in rej_vals:
                        state_errors.append(f"Missing rejected value {v}; got {rej_vals}")
                for v in exp_state.get("scheduled_values", []):
                    if v not in sched_vals:
                        state_errors.append(f"Missing scheduled value {v}; got {sched_vals}")
                for v in exp_state.get("pending_values", []):
                    if v not in pend_vals:
                        state_errors.append(f"Missing pending_review value {v}; got {pend_vals}")
                if "open_conflicts" in exp_state and len(open_confs) != exp_state["open_conflicts"]:
                    state_errors.append(f"Expected open_conflicts={exp_state['open_conflicts']}, got {len(open_confs)}")
                if exp_state.get("supersedes_expected") and not stack["state"].supersedes:
                    state_errors.append("Expected SUPERSEDES relationship missing")
                if exp_state.get("supersedes_expected") and apply_res.superseded_memory is None:
                    state_errors.append("Expected superseded_memory reference missing")
                if exp_state.get("dependency_impacts"):
                    impacted_names = {a.canonical_name for a in dec.affected_entities}
                    for d_name in exp_state["dependency_impacts"]:
                        if d_name not in impacted_names:
                            state_errors.append(f"Expected dependency impact {d_name} missing from {impacted_names}")
                # Check Chroma exclusion for archived records and isolation of rejected records
                col = stack["chroma"].ensure_collection()
                chroma_records = stack["chroma"].list_all_records() if col is not None else {}
                for rm in all_mems:
                    if rm.status.value == "archived" and rm.memory_id in chroma_records:
                        state_errors.append(f"archived memory {rm.memory_id} leaked into ChromaDB index")
                    elif rm.status.value == "rejected" and rm.memory_id in chroma_records:
                        if chroma_records[rm.memory_id].get("status") != "rejected":
                            state_errors.append(f"rejected memory {rm.memory_id} indexed in ChromaDB without status='rejected' tag")
                # Verify audit events written
                if not stack["state"].events:
                    state_errors.append("No MemoryEvent audit log recorded")
                applied_ok = len(state_errors) == 0
            except Exception as exc:  # noqa: BLE001
                state_errors.append(f"Apply exception: {exc}")
                applied_ok = False

            cls_exact = pred_op == exp_op
            cls_acc = pred_op in acceptable
            row = {
                "case_id": c["case_id"],
                "split": c["split"],
                "domain": c["domain"],
                "category": c["category"],
                "expected_decision": exp_op,
                "predicted_decision": pred_op,
                "expected_conflict_type": c["expected_conflict_type"],
                "predicted_conflict_type": dec.conflict_type.value,
                "classification_exact": cls_exact,
                "classification_acceptable": cls_acc,
                "application_state_passed": applied_ok,
                "confidence_score": dec.confidence.confidence_score,
                "strength_band": dec.confidence.strength_band,
                "state_errors": state_errors,
                "reason_codes": dec.reason_codes,
                "latency_ms": dec.reasoning_latency_ms,
            }
            rows.append(row)
            if not (cls_acc and applied_ok):
                failed_cases.append(row)
        finally:
            stack["cleanup"]()

    overall = _compute_multiclass(rows)
    by_split = {sp: _compute_multiclass([r for r in rows if r["split"] == sp]) for sp in ("dev", "validation", "held_out")}
    by_domain = {dom: _compute_multiclass([r for r in rows if r["domain"] == dom]) for dom in sorted({c["domain"] for c in cases})}

    # Dedicated Temporal, Context, and Provenance category rollups
    temporal_cats = {"temporal_update", "out_of_order_historical_backfill", "future_scheduled_change"}
    temporal_rows = [r for r in rows if r["category"] in temporal_cats]
    context_rows = [r for r in rows if r["category"] in {"context_difference_coexist", "multi_valued_coexist", "ambiguous_context_flag"}]
    false_ctx_contra = sum(
        1 for r in rows
        if r["category"] in {"context_difference_coexist", "multi_valued_coexist"} and not r["classification_exact"]
    )
    same_source_rows = [r for r in rows if r["category"] == "same_source_repeat_merge"]
    indep_merge_rows = [r for r in rows if r["category"] == "semantic_duplicate_merge"]
    weak_reject_rows = [r for r in rows if r["category"] == "weak_claim_reject"]

    avg_same_src_conf = (
        round(sum(r["confidence_score"] for r in same_source_rows) / len(same_source_rows), 4)
        if same_source_rows else None
    )
    avg_indep_merge_conf = (
        round(sum(r["confidence_score"] for r in indep_merge_rows) / len(indep_merge_rows), 4)
        if indep_merge_rows else None
    )
    avg_weak_rej_conf = (
        round(sum(r["confidence_score"] for r in weak_reject_rows) / len(weak_reject_rows), 4)
        if weak_reject_rows else None
    )

    temporal_metrics = {
        "total_temporal_cases": len(temporal_rows),
        "temporal_decision_accuracy": (
            round(sum(1 for r in temporal_rows if r["classification_acceptable"]) / len(temporal_rows), 4)
            if temporal_rows else None
        ),
        "temporal_state_integrity_accuracy": (
            round(sum(1 for r in temporal_rows if r["application_state_passed"]) / len(temporal_rows), 4)
            if temporal_rows else None
        ),
    }

    context_metrics = {
        "total_context_cases": len(context_rows),
        "context_classification_accuracy": (
            round(sum(1 for r in context_rows if r["classification_acceptable"]) / len(context_rows), 4)
            if context_rows else None
        ),
        "context_state_integrity_accuracy": (
            round(sum(1 for r in context_rows if r["application_state_passed"]) / len(context_rows), 4)
            if context_rows else None
        ),
        "false_contradiction_across_contexts_count": false_ctx_contra,
    }

    provenance_metrics = {
        "independent_merge_avg_confidence": avg_indep_merge_conf,
        "same_source_repeat_avg_confidence": avg_same_src_conf,
        "weak_rejected_claim_avg_confidence": avg_weak_rej_conf,
        "corroboration_exceeds_same_source_repeat": (
            avg_indep_merge_conf is not None
            and avg_same_src_conf is not None
            and avg_indep_merge_conf > avg_same_src_conf
        ),
        "authoritative_exceeds_weak_rejected": (
            avg_indep_merge_conf is not None
            and avg_weak_rej_conf is not None
            and avg_indep_merge_conf > avg_weak_rej_conf
        ),
        "heuristic_disclaimer": "Heuristic evidence strength scores from configured source policy; not calibrated probabilities.",
    }

    return {
        "run_id": f"P7-DEC-{utc_now_iso()[:19]}",
        "executed_at": utc_now_iso(),
        "dataset_version": payload["dataset_version"],
        "dataset_size": len(cases),
        "environment": collect_environment_metadata(),
        "overall": overall,
        "by_split": by_split,
        "by_domain": by_domain,
        "temporal_metrics": temporal_metrics,
        "context_metrics": context_metrics,
        "provenance_metrics": provenance_metrics,
        "unsafe_replace_count": unsafe_replaces,
        "latency": latency_stats(latencies),
        "failed_count": len(failed_cases),
        "failed_cases": failed_cases,
    }


def write_decision_outputs(res: dict[str, Any], out_dir: Path = RESULTS_DIR) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "decision_metrics.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    (out_dir / "temporal_metrics.json").write_text(
        json.dumps({"run_id": res["run_id"], "executed_at": res["executed_at"], **res["temporal_metrics"]}, indent=2),
        encoding="utf-8",
    )
    (out_dir / "context_metrics.json").write_text(
        json.dumps({"run_id": res["run_id"], "executed_at": res["executed_at"], **res["context_metrics"], "provenance_metrics": res["provenance_metrics"]}, indent=2),
        encoding="utf-8",
    )

    # Save 8x8 confusion matrix CSV cleanly
    cm = res["overall"]["confusion_matrix"]
    with (out_dir / "confusion_matrix.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["expected_vs_predicted", *ALL_OPS])
        for exp_op in ALL_OPS:
            writer.writerow([exp_op, *[cm[exp_op][pred_op] for pred_op in ALL_OPS]])


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate Phase 7 Decision Engine & State Integrity")
    parser.add_argument("--out-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()

    res = run_decision_evaluation()
    write_decision_outputs(res, args.out_dir)
    print(json.dumps({
        "overall_classification_accuracy": res["overall"]["decision_classification_accuracy"],
        "overall_acceptable_accuracy": res["overall"]["decision_acceptable_accuracy"],
        "overall_state_accuracy": res["overall"]["decision_application_state_accuracy"],
        "held_out_classification": res["by_split"]["held_out"]["decision_classification_accuracy"],
        "held_out_state": res["by_split"]["held_out"]["decision_application_state_accuracy"],
        "unsafe_replaces": res["unsafe_replace_count"],
        "failed_count": res["failed_count"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
