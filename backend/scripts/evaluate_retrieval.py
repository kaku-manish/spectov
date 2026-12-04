"""Phase 7 Context-Aware Retrieval, K={1,3,5,10} Metrics & 6-Step Ablation Evaluation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from backend.models.entity import DependencyCreateRequest
from backend.models.memory import MemoryCreateRequest, MemoryStatus
from backend.models.query import QueryRequest
from backend.models.source import SourceCreateRequest
from backend.scripts.phase7_common import (
    DATASET_DIR,
    RESULTS_DIR,
    build_isolated_stack,
    collect_environment_metadata,
    get_shared_embeddings,
    latency_stats,
)
from backend.utils.status_helpers import utc_now_iso


def populate_retrieval_corpus(stack: dict[str, Any], corpus: dict[str, Any]) -> None:
    """Seed the frozen multi-domain evaluation graph and vector store deterministically."""
    for fx in corpus["sources"]:
        stack["source_service"].create_source(
            SourceCreateRequest(
                source_id=fx["source_id"],
                source_name=fx["source_name"],
                source_type=fx["source_type"],
                reliability_score=fx.get("reliability_score"),
                verified=bool(fx.get("verified", False)),
            )
        )

    for ent in corpus["entities"]:
        stack["entity_repo"].create(
            entity_id=ent["entity_id"],
            canonical_name=ent["canonical_name"],
            normalized_name=ent["canonical_name"].strip().lower(),
            entity_type=ent["entity_type"],
            aliases=ent.get("aliases") or [],
            normalized_aliases=[a.lower() for a in (ent.get("aliases") or [])],
            description=ent.get("description"),
            created_at="2026-01-01T00:00:00Z",
        )

    for dep in corpus["dependencies"]:
        stack["entity_service"].add_dependency(
            dep["source"],
            DependencyCreateRequest(
                target_entity_id=dep["target"],
                description=dep.get("desc"),
            ),
        )

    src_map = {fx["source_id"]: fx for fx in corpus["sources"]}
    for m in corpus["memories"]:
        fx = src_map[m["source_id"]]
        created = stack["memory_repo"].create(
            {
                "memory_id": m["memory_id"],
                "entity_id": m["entity_id"],
                "source_id": m["source_id"],
                "context_id": f"CTX-{hash(json.dumps(m.get('context') or {}, sort_keys=True)) & 0xFFFFFF:06x}",
                "context_name": json.dumps(m.get("context") or {}, sort_keys=True),
                "context_type": "structured",
                "normalized_key": json.dumps(m.get("context") or {}, sort_keys=True),
                "context_json": json.dumps(m.get("context") or {}, sort_keys=True),
                "context_description": json.dumps(m.get("context") or {}),
                "property": m["property"],
                "value": m["value"],
                "data_type": "string",
                "raw_text": m["raw_text"],
                "confidence": m.get("confidence", fx.get("reliability_score")),
                "valid_from": m.get("valid_from"),
                "valid_until": m.get("valid_until"),
                "recorded_at": "2026-06-01T00:00:00Z",
                "updated_at": None,
                "status": m["status"],
                "version": 1,
                "tags": [],
                "metadata_json": json.dumps(m.get("metadata") or {}),
                "vector_status": "pending_index",
                "event_id": f"EVT-{m['memory_id']}",
                "event_action": "CREATED",
                "event_reason": "Phase 7 evaluation corpus seed",
                "new_state_json": "{}",
            }
        )
        if m.get("supersedes"):
            stack["state"].supersedes.append((m["memory_id"], m["supersedes"]))
        # Fair baseline vector corpus indexes all non-empty memories (mirroring typical vector DB without lifecycle filters)
        stack["vector_service"].index_memory_record(created, memory_repo=stack["memory_repo"])

    for cf in corpus["conflicts"]:
        stack["conflict_repo"].create(
            {
                "conflict_id": cf["conflict_id"],
                "existing_memory_id": cf["existing_memory_id"],
                "incoming_memory_id": cf["incoming_memory_id"],
                "conflict_type": cf["conflict_type"],
                "severity": "medium",
                "status": cf["status"],
                "description": cf["description"],
                "detected_at": "2026-06-02T00:00:00Z",
                "resolved_at": None,
                "resolution": None,
                "mark_incoming_disputed": False,
                "event_id": f"EVT-{cf['conflict_id']}",
                "incoming_prev_status": "pending_review",
                "prev_state_json": "{}",
                "new_state_json": "{}",
                "registration_mode": "auto",
            }
        )

    for dec in corpus["decisions"]:
        stack["state"].decisions[dec["decision_id"]] = {
            "decision_id": dec["decision_id"],
            "recommended_action": dec["recommended_action"],
            "selected_action": dec["selected_action"],
            "conflict_type": dec["conflict_type"],
            "execution_status": dec["execution_status"],
            "incoming_memory": {"entity": dec["entity"], "property": dec["property"], "value": dec["value"]},
            "matched_memory_ids": dec["matched_memory_ids"],
            "resulting_memory_ids": dec["resulting_memory_ids"],
            "explanation": dec["explanation"],
            "confidence": {
                "confidence_score": dec["confidence_score"],
                "strength_band": "low",
                "factors": {
                    "source_reliability": 0.35,
                    "independent_corroboration": 0.0,
                    "temporal_quality": 0.4,
                    "context_quality": 0.6,
                    "evidence_consistency": 0.0,
                },
            },
            "reason_codes": ["STEP12_WEAK_UNVERIFIED_CLAIM_REJECTED"],
            "created_at": "2026-06-02T00:00:00Z",
        }


def _metrics_at_k(ranked_ids: list[str], expected_ids: list[str], excluded_ids: list[str], k: int) -> dict[str, float]:
    top_k = ranked_ids[:k]
    exp_set = set(expected_ids)
    exc_set = set(excluded_ids)
    if not exp_set:
        # Abstention question: ideal top_k omits excluded authoritative traps
        clean = not bool(set(top_k) & exc_set) and len(top_k) == 0
        return {"recall": 1.0 if clean else 0.0, "precision": 1.0 if clean else 0.0, "hit": 1.0 if clean else 0.0}
    hits = len(set(top_k) & exp_set)
    return {
        "recall": hits / len(exp_set),
        "precision": hits / len(top_k) if top_k else 0.0,
        "hit": 1.0 if hits > 0 else 0.0,
    }


def _reciprocal_rank(ranked_ids: list[str], expected_ids: list[str]) -> float:
    exp_set = set(expected_ids)
    if not exp_set:
        return 1.0 if not ranked_ids else 0.0
    for idx, mid in enumerate(ranked_ids, start=1):
        if mid in exp_set:
            return 1.0 / idx
    return 0.0


def run_retrieval_evaluation(dataset_path: Path | None = None, *, include_ablation: bool = True) -> dict[str, Any]:
    ds_file = dataset_path or (DATASET_DIR / "retrieval_questions.json")
    payload = json.loads(ds_file.read_text(encoding="utf-8"))
    corpus = payload["corpus"]
    questions = payload["questions"]
    emb = get_shared_embeddings()

    stack = build_isolated_stack(embedding_service=emb)
    try:
        populate_retrieval_corpus(stack, corpus)

        per_q: list[dict[str, Any]] = []
        latencies: list[float] = []
        k_values = (1, 3, 5, 10)
        k_accum = {k: {"recall": [], "precision": [], "hit": []} for k in k_values}
        mrr_scores: list[float] = []

        for q in questions:
            req = QueryRequest(
                question=q["question"],
                as_of_date=q.get("as_of_date"),
                context_override=q.get("context_override"),
                reference_now=q.get("reference_time"),
                top_k=10,
                include_sources=True,
                include_retrieval_trace=True,
            )
            ret = stack["retrieval_service"].retrieve(req, allow_gemini_parser=False)
            latencies.append(float(ret.retrieval_latency_ms))
            selected_ids = [m.memory_id for m in ret.selected_memories]
            candidate_ids = [m.memory_id for m in (ret.selected_memories + ret.conflicting_memories + ret.scheduled_memories)]
            exp_ids = q["expected_memory_ids"]
            exc_ids = q.get("excluded_authoritative_memory_ids") or []

            for k in k_values:
                mk = _metrics_at_k(selected_ids, exp_ids, exc_ids, k)
                k_accum[k]["recall"].append(mk["recall"])
                k_accum[k]["precision"].append(mk["precision"])
                k_accum[k]["hit"].append(mk["hit"])

            mrr_scores.append(_reciprocal_rank(selected_ids, exp_ids))

            if q.get("expect_abstain"):
                acc_ok = len(selected_ids) == 0
            else:
                acc_ok = bool(set(exp_ids) & set(selected_ids)) and not bool(set(exc_ids) & set(selected_ids))

            per_q.append({
                "question_id": q["question_id"],
                "split": q["split"],
                "domain": q["domain"],
                "category": q["category"],
                "selected_ids": selected_ids,
                "candidate_pool_size": len(candidate_ids),
                "expected_ids": exp_ids,
                "passed": acc_ok,
                "latency_ms": ret.retrieval_latency_ms,
            })

        def avg(xs: list[float]) -> float:
            return round(sum(xs) / len(xs), 4) if xs else 0.0

        metrics_by_k = {
            f"k={k}": {
                "recall_at_k": avg(k_accum[k]["recall"]),
                "precision_at_k": avg(k_accum[k]["precision"]),
                "hit_rate_at_k": avg(k_accum[k]["hit"]),
            }
            for k in k_values
        }

        by_category: dict[str, Any] = {}
        for cat in sorted({r["category"] for r in per_q}):
            sub = [r for r in per_q if r["category"] == cat]
            by_category[cat] = {
                "count": len(sub),
                "accuracy": round(sum(1 for r in sub if r["passed"]) / len(sub), 4),
            }

        by_split: dict[str, Any] = {}
        for sp in ("dev", "validation", "held_out"):
            sub = [r for r in per_q if r["split"] == sp]
            by_split[sp] = {
                "count": len(sub),
                "accuracy": round(sum(1 for r in sub if r["passed"]) / len(sub), 4) if sub else None,
            }

        ablation_results: list[dict[str, Any]] = []
        if include_ablation:
            # 6 configurations tested over identical questions cleanly via real component queries
            sample_qs = questions
            # Config 1: Vector only (raw Chroma top-5 no filters)
            c1_ok = 0
            # Config 2: Hybrid Vector+Graph (candidate retrieval without temporal/context/conflict filters)
            c2_ok = 0
            # Config 3: Hybrid + Temporal filter
            c3_ok = 0
            # Config 4: Hybrid + Context filter
            c4_ok = 0
            # Config 5: Hybrid + Conflict filter
            c5_ok = 0
            # Config 6: Full MemoryMesh Pipeline
            c6_ok = sum(1 for r in per_q if r["passed"])

            for q in sample_qs:
                exp = set(q["expected_memory_ids"])
                exc = set(q.get("excluded_authoritative_memory_ids") or [])
                q_vec = emb.embed_text(q["question"])
                vec_ids = [h["memory_id"] for h in stack["chroma"].query_similar(embedding=q_vec, top_k=5)]
                if q.get("expect_abstain"):
                    c1_ok += int(len(vec_ids) == 0)
                else:
                    c1_ok += int(bool(exp & set(vec_ids)) and not bool(exc & set(vec_ids)))

                sq = stack["retrieval_service"]._parser.parse(  # type: ignore[attr-defined]
                    q["question"],
                    as_of_date=q.get("as_of_date"),
                    context_override=q.get("context_override"),
                    reference_now=q.get("reference_time"),
                    allow_gemini_fallback=False,
                )
                raw_bundle = stack["retrieval_service"]._hybrid.retrieve(sq, top_k=10)  # type: ignore[attr-defined]
                cands = raw_bundle["memories"]
                cand_id_set = {c.memory_id for c in cands}
                ab_conflicts, ab_decisions = stack["retrieval_service"]._graph.gather_conflicts_and_decisions(cand_id_set)  # type: ignore[attr-defined]
                ab_dec_ids: set[str] = set()
                for d in ab_decisions:
                    ab_dec_ids.update(d.matched_memory_ids)
                    ab_dec_ids.update(d.resulting_memory_ids)

                raw_ids = [c.memory_id for c in cands[:5]]
                if q.get("expect_abstain"):
                    c2_ok += int(len(raw_ids) == 0)
                else:
                    c2_ok += int(bool(exp & set(raw_ids)) and not bool(exc & set(raw_ids)))

                # Config 3: Temporal filter only
                t_filtered = [
                    c for c in cands
                    if stack["retrieval_service"]._temporal_filter.evaluate_candidate(  # type: ignore[attr-defined]
                        c, sq, reference_now=q.get("reference_time")
                    )[0] != "excluded"
                ]
                t_ids = [c.memory_id for c in t_filtered[:5]]
                c3_ok += int(len(t_ids) == 0 if q.get("expect_abstain") else (bool(exp & set(t_ids)) and not bool(exc & set(t_ids))))

                # Config 4: Context filter only
                ctx_filtered = [
                    c for c in cands
                    if stack["retrieval_service"]._context_filter.evaluate_candidate(c, sq)[0]  # type: ignore[attr-defined]
                ]
                ctx_ids = [c.memory_id for c in ctx_filtered[:5]]
                c4_ok += int(len(ctx_ids) == 0 if q.get("expect_abstain") else (bool(exp & set(ctx_ids)) and not bool(exc & set(ctx_ids))))

                # Config 5: Conflict-aware filter only
                cnf_filtered = [
                    c for c in cands
                    if stack["retrieval_service"]._conflict_filter.evaluate_candidate(  # type: ignore[attr-defined]
                        c, sq, related_conflicts=ab_conflicts, related_decision_memory_ids=ab_dec_ids
                    )[0] != "excluded"
                ]
                cnf_ids = [c.memory_id for c in cnf_filtered[:5]]
                c5_ok += int(len(cnf_ids) == 0 if q.get("expect_abstain") else (bool(exp & set(cnf_ids)) and not bool(exc & set(cnf_ids))))

            n_q = len(sample_qs)
            ablation_results = [
                {"configuration": "1. Vector Retrieval Only (ChromaDB top-5)", "accuracy": round(c1_ok / n_q, 4), "passed": c1_ok, "total": n_q},
                {"configuration": "2. Hybrid Retrieval (Vector + Graph, unfiltered)", "accuracy": round(c2_ok / n_q, 4), "passed": c2_ok, "total": n_q},
                {"configuration": "3. Hybrid + Temporal Validity Filter", "accuracy": round(c3_ok / n_q, 4), "passed": c3_ok, "total": n_q},
                {"configuration": "4. Hybrid + Context Scoping Filter", "accuracy": round(c4_ok / n_q, 4), "passed": c4_ok, "total": n_q},
                {"configuration": "5. Hybrid + Conflict-Aware Filter", "accuracy": round(c5_ok / n_q, 4), "passed": c5_ok, "total": n_q},
                {"configuration": "6. Full MemoryMesh Phase 5 Pipeline", "accuracy": round(c6_ok / n_q, 4), "passed": c6_ok, "total": n_q},
            ]

        return {
            "run_id": f"P7-RET-{utc_now_iso()[:19]}",
            "executed_at": utc_now_iso(),
            "dataset_version": payload["dataset_version"],
            "corpus_memories": len(corpus["memories"]),
            "total_questions": len(questions),
            "environment": collect_environment_metadata(),
            "overall_accuracy": round(sum(1 for r in per_q if r["passed"]) / len(per_q), 4),
            "mrr": avg(mrr_scores),
            "metrics_by_k": metrics_by_k,
            "by_split": by_split,
            "by_category": by_category,
            "latency": latency_stats(latencies),
            "ablation_study": ablation_results,
            "failed_questions": [r for r in per_q if not r["passed"]],
        }
    finally:
        stack["cleanup"]()


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate Phase 7 Retrieval & Ablation")
    parser.add_argument("--out", type=Path, default=RESULTS_DIR / "retrieval_metrics.json")
    args = parser.parse_args()

    res = run_retrieval_evaluation()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    (args.out.parent / "ablation_metrics.json").write_text(
        json.dumps({"run_id": res["run_id"], "executed_at": res["executed_at"], "ablation_study": res["ablation_study"]}, indent=2),
        encoding="utf-8",
    )
    print(json.dumps({
        "overall_accuracy": res["overall_accuracy"],
        "mrr": res["mrr"],
        "k=5": res["metrics_by_k"]["k=5"],
        "held_out": res["by_split"]["held_out"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
