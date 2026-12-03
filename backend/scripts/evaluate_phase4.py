"""Phase 4 benchmark evaluation runner computing Precision, Recall, F1, Confusion Matrix, and Latency."""

import argparse
import json
from pathlib import Path
import sys
from typing import Any

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from backend.config import Settings
from backend.models.context import build_context_identity
from backend.models.decision import DecisionOperation
from backend.models.entity import normalize_entity_name
from backend.models.reasoning import ConflictClassification, ReasoningEvaluateRequest
from backend.services.policy_service import PolicyService
from backend.services.reasoning_service import ReasoningService
from backend.tests.in_memory_store import (
    FakeConflictRepository,
    FakeDecisionRepository,
    FakeEntityRepository,
    FakeMemoryRepository,
    FakeSourceRepository,
    InMemoryGraphState,
)
from backend.utils.status_helpers import utc_now_iso

DATASET_PATH = _PROJECT_ROOT / "data" / "sample_memories.json"
ALL_ACTIONS = [op.value for op in DecisionOperation]


def run_phase4_benchmark(dataset_path: Path = DATASET_PATH) -> dict[str, Any]:
    """Execute all labeled Phase 4 evaluation scenarios deterministically in isolated graph state."""
    data = json.loads(dataset_path.read_text(encoding="utf-8"))
    scenarios = data.get("phase4_evaluation_scenarios", [])

    policy_service = PolicyService(Settings(app_env="test"))
    confusion: dict[str, dict[str, int]] = {
        exp: {pred: 0 for pred in ALL_ACTIONS} for exp in ALL_ACTIONS
    }

    tp_conf = fp_conf = fn_conf = 0
    dup_total = dup_correct = 0
    temp_total = temp_correct = 0
    ctx_total = ctx_correct = 0
    dep_total = dep_correct = 0
    dec_correct = 0
    unsafe_replaces = 0
    latencies: list[float] = []
    results: list[dict[str, Any]] = []

    for sc in scenarios:
        state = InMemoryGraphState()
        ent_repo = FakeEntityRepository(state)
        src_repo = FakeSourceRepository(state)
        mem_repo = FakeMemoryRepository(state)
        cnf_repo = FakeConflictRepository(state)
        dec_repo = FakeDecisionRepository(state)

        for s in sc.get("setup_sources", []):
            state.sources[s["source_id"]] = {
                "source_id": s["source_id"],
                "source_name": s["source_name"],
                "source_type": s["source_type"],
                "reliability_score": s.get("reliability_score"),
                "verified": bool(s.get("verified", False)),
                "description": s.get("description"),
                "created_at": utc_now_iso(),
            }

        for e in sc.get("setup_entities", []):
            norm = normalize_entity_name(e["canonical_name"])
            state.entities[e["entity_id"]] = {
                "entity_id": e["entity_id"],
                "canonical_name": e["canonical_name"],
                "normalized_name": norm,
                "entity_type": e.get("entity_type", "concept"),
                "aliases": list(e.get("aliases", [])),
                "normalized_aliases": [normalize_entity_name(a) for a in e.get("aliases", [])],
                "description": None,
                "created_at": utc_now_iso(),
            }

        for m in sc.get("setup_memories", []):
            ctx_id, ctx_name, ctx_type, ctx_key = build_context_identity(m.get("context") or {})
            if ctx_id not in state.contexts:
                state.contexts[ctx_id] = {
                    "context_id": ctx_id,
                    "context_name": ctx_name,
                    "context_type": ctx_type,
                    "normalized_key": ctx_key,
                    "context_json": json.dumps(m.get("context") or {}, sort_keys=True),
                    "description": None,
                }
            state.memories[m["memory_id"]] = {
                "memory_id": m["memory_id"],
                "entity_id": m["entity_id"],
                "source_id": m["source_id"],
                "context_id": ctx_id,
                "property": m["property"],
                "value": m["value"],
                "data_type": m.get("data_type", "string"),
                "raw_text": m["raw_text"],
                "confidence": m.get("confidence"),
                "status": m.get("status", "current"),
                "valid_from": m.get("valid_from"),
                "valid_until": m.get("valid_until"),
                "recorded_at": m.get("recorded_at") or utc_now_iso(),
                "updated_at": None,
                "version": m.get("version", 1),
                "tags": [],
                "metadata_json": json.dumps(m.get("metadata", {})),
                "vector_status": "indexed",
            }

        for d in sc.get("setup_dependencies", []):
            state.dependencies.append(
                {
                    "source_entity_id": d["source_entity_id"],
                    "target_entity_id": d["target_entity_id"],
                    "relationship_type": d.get("relationship_type", "DEPENDS_ON"),
                    "description": d.get("description"),
                    "created_at": utc_now_iso(),
                }
            )

        reasoning = ReasoningService(
            policy_service=policy_service,
            memory_repo=mem_repo,
            entity_repo=ent_repo,
            source_repo=src_repo,
            conflict_repo=cnf_repo,
            decision_repo=dec_repo,
        )
        req = ReasoningEvaluateRequest(**sc["incoming"])
        dec = reasoning.evaluate_claim(req, persist_decision=True)

        exp_act = sc["expected_action"]
        pred_act = dec.recommended_action.value
        confusion[exp_act][pred_act] = confusion[exp_act].get(pred_act, 0) + 1
        latencies.append(dec.reasoning_latency_ms)

        if pred_act == exp_act:
            dec_correct += 1
        if pred_act == "REPLACE" and exp_act != "REPLACE":
            unsafe_replaces += 1

        exp_conf_pos = bool(sc.get("is_conflict_positive", False))
        pred_conf_pos = dec.conflict_type in {
            ConflictClassification.DIRECT_CONTRADICTION,
            ConflictClassification.NEGATION_CONFLICT,
            ConflictClassification.SOURCE_DISAGREEMENT,
            ConflictClassification.TEMPORAL_OVERLAP,
            ConflictClassification.PARTIAL_INFORMATION,
        }
        if exp_conf_pos and pred_conf_pos:
            tp_conf += 1
        elif not exp_conf_pos and pred_conf_pos:
            fp_conf += 1
        elif exp_conf_pos and not pred_conf_pos:
            fn_conf += 1

        if sc.get("is_duplicate_positive"):
            dup_total += 1
            if dec.duplicate_assessment and dec.duplicate_assessment.is_duplicate:
                dup_correct += 1

        if sc["category"] in {
            "temporal_migration",
            "historical_backfill",
            "future_scheduled_change",
            "invalid_temporal_range",
            "ambiguous_temporal_date",
        }:
            temp_total += 1
            if pred_act == exp_act:
                temp_correct += 1

        if sc["category"] in {"context_coexistence", "ambiguous_context"}:
            ctx_total += 1
            if pred_act == exp_act:
                ctx_correct += 1

        if "expected_affected_entity_ids" in sc:
            dep_total += 1
            found_ids = {item.entity_id for item in dec.affected_entities}
            if set(sc["expected_affected_entity_ids"]).issubset(found_ids):
                dep_correct += 1

        results.append(
            {
                "scenario_id": sc["scenario_id"],
                "category": sc["category"],
                "expected_action": exp_act,
                "predicted_action": pred_act,
                "expected_conflict_type": sc["expected_conflict_type"],
                "predicted_conflict_type": dec.conflict_type.value,
                "confidence": dec.confidence.confidence_score,
                "strength_band": dec.confidence.strength_band,
                "latency_ms": dec.reasoning_latency_ms,
                "passed": pred_act == exp_act and dec.conflict_type.value == sc["expected_conflict_type"],
            }
        )

    total = len(scenarios)
    precision = round(tp_conf / (tp_conf + fp_conf), 4) if (tp_conf + fp_conf) else 1.0
    recall = round(tp_conf / (tp_conf + fn_conf), 4) if (tp_conf + fn_conf) else 1.0
    f1 = (
        round(2 * precision * recall / (precision + recall), 4)
        if (precision + recall)
        else 0.0
    )

    return {
        "total_scenarios": total,
        "conflict_precision": precision,
        "conflict_recall": recall,
        "conflict_f1": f1,
        "decision_accuracy": round(dec_correct / total, 4) if total else 0.0,
        "duplicate_accuracy": round(dup_correct / dup_total, 4) if dup_total else 1.0,
        "temporal_accuracy": round(temp_correct / temp_total, 4) if temp_total else 1.0,
        "context_accuracy": round(ctx_correct / ctx_total, 4) if ctx_total else 1.0,
        "dependency_recall": round(dep_correct / dep_total, 4) if dep_total else 1.0,
        "unsafe_replace_count": unsafe_replaces,
        "unsafe_replace_rate": round(unsafe_replaces / total, 4) if total else 0.0,
        "avg_reasoning_latency_ms": round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
        "confusion_matrix": confusion,
        "scenario_results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Phase 4 benchmark evaluation suite.")
    parser.add_argument("--json", action="store_true", help="Print full JSON metrics")
    args = parser.parse_args()
    summary = run_phase4_benchmark()
    if args.json:
        print(json.dumps(summary, indent=2))
        return 0

    print("=== MemoryMesh Phase 4 Benchmark Evaluation ===")
    print(f"Total Scenarios         : {summary['total_scenarios']}")
    print(f"Conflict Precision      : {summary['conflict_precision']:.2%}")
    print(f"Conflict Recall         : {summary['conflict_recall']:.2%}")
    print(f"Conflict F1             : {summary['conflict_f1']:.2%}")
    print(f"Decision Accuracy       : {summary['decision_accuracy']:.2%}")
    print(f"Duplicate Accuracy      : {summary['duplicate_accuracy']:.2%}")
    print(f"Temporal Accuracy       : {summary['temporal_accuracy']:.2%}")
    print(f"Context Accuracy        : {summary['context_accuracy']:.2%}")
    print(f"Unsafe Replace Rate     : {summary['unsafe_replace_rate']:.2%} ({summary['unsafe_replace_count']})")
    print(f"Avg Reasoning Latency   : {summary['avg_reasoning_latency_ms']:.2f} ms")
    print("\n8x8 Confusion Matrix (rows=expected, cols=predicted):")
    header = "EXPECTED\\PRED  " + " ".join(f"{op:>7}" for op in ALL_ACTIONS)
    print(header)
    for exp in ALL_ACTIONS:
        row_str = f"{exp:<14}" + " ".join(f"{summary['confusion_matrix'][exp][p]:>7}" for p in ALL_ACTIONS)
        print(row_str)

    failed = [r for r in summary["scenario_results"] if not r["passed"]]
    if failed:
        print(f"\nFailed scenarios ({len(failed)}):")
        for f in failed:
            print(f"  - {f['scenario_id']}: expected {f['expected_action']}/{f['expected_conflict_type']}, got {f['predicted_action']}/{f['predicted_conflict_type']}")
        return 1
    print("\nAll 18 benchmark scenarios matched expected actions and conflict classifications.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
