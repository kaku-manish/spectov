"""Phase 7 Evidence-Grounded QA, Citations, Multi-Turn, Dependency Impact & Baseline RAG Comparison."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import time
from typing import Any

from backend.config import load_settings
from backend.models.entity import DependencyCreateRequest
from backend.models.memory import MemoryCreateRequest, MemoryStatus
from backend.models.query import QueryRequest
from backend.models.source import SourceCreateRequest
from backend.scripts.evaluate_baseline_rag import BaselineVectorRAG
from backend.scripts.evaluate_retrieval import populate_retrieval_corpus
from backend.scripts.phase7_common import (
    DATASET_DIR,
    RESULTS_DIR,
    build_isolated_stack,
    collect_environment_metadata,
    get_shared_embeddings,
    latency_stats,
)
from backend.services.gemini_service import GeminiService
from backend.utils.status_helpers import elapsed_ms, utc_now_iso


def _contains_any_abstain_phrase(text: str) -> bool:
    low = text.lower()
    return any(
        tok in low
        for tok in (
            "insufficient",
            "no reliable memory",
            "no relevant",
            "not found",
            "cannot verify",
            "no evidence",
            "no stored memory",
        )
    )


def _evaluate_dependency_edge_suite(emb: Any) -> dict[str, Any]:
    """Verify multi-hop, diamond DAG, cycle guard, and unrelated-branch exclusion explicitly."""
    stack = build_isolated_stack(embedding_service=emb)
    try:
        stack["source_service"].create_source(
            SourceCreateRequest(
                source_id="SRC-DEP-TEST",
                source_name="CMDB",
                source_type="Official database",
                reliability_score=0.95,
                verified=True,
            )
        )
        # Create graph:
        # RootSvc <- MidA <- LeafSvc
        # RootSvc <- MidB <- LeafSvc (diamond DAG)
        # SelfCycle <-> RootSvc (cycle edge)
        # IsolatedSvc (unrelated)
        for eid, cname in (
            ("ENT-ROOT", "Core Auth DB"),
            ("ENT-MIDA", "Session Gateway"),
            ("ENT-MIDB", "Token Issuer"),
            ("ENT-LEAF", "Customer Portal"),
            ("ENT-CYC", "Audit Collector"),
            ("ENT-UNREL", "HR Payroll Batch"),
        ):
            stack["entity_repo"].create(
                entity_id=eid,
                canonical_name=cname,
                normalized_name=cname.lower(),
                entity_type="infrastructure",
                aliases=[],
                normalized_aliases=[],
                description=None,
                created_at="2026-01-01T00:00:00Z",
            )

        for src, tgt in (
            ("ENT-MIDA", "ENT-ROOT"),
            ("ENT-MIDB", "ENT-ROOT"),
            ("ENT-LEAF", "ENT-MIDA"),
            ("ENT-LEAF", "ENT-MIDB"),
            ("ENT-CYC", "ENT-ROOT"),
            ("ENT-ROOT", "ENT-CYC"),  # Intentional cycle back-edge
        ):
            stack["entity_service"].add_dependency(src, DependencyCreateRequest(target_entity_id=tgt))

        root_mem = stack["memory_service"].create_memory(
            MemoryCreateRequest(
                entity="Core Auth DB",
                entity_type="infrastructure",
                property="database_version",
                value="16.4",
                raw_text="Core Auth DB runs PostgreSQL 16.4.",
                source_id="SRC-DEP-TEST",
                status=MemoryStatus.CURRENT,
            )
        )

        # Evaluate multi-hop + diamond deduplication + cycle termination + unrelated isolation
        impact_3hop = stack["reasoning_service"].get_memory_impact(root_mem.memory_id, max_depth=4)
        affected_names = [it.canonical_name for it in impact_3hop.potentially_affected_entities]
        affected_set = set(affected_names)
        expected_downstream = {"Session Gateway", "Token Issuer", "Customer Portal", "Audit Collector"}
        diamond_dedup = len(affected_names) == len(affected_set)
        unrelated_excluded = "HR Payroll Batch" not in affected_set
        hop2_present = "Customer Portal" in affected_set
        cycle_guarded = expected_downstream.issubset(affected_set)

        # Verify QA endpoint retrieval integrates dependency paths cleanly
        ret = stack["retrieval_service"].retrieve(
            QueryRequest(question="Which downstream systems depend on Core Auth DB?", top_k=8),
            allow_gemini_parser=False,
        )
        qa_deps = {d.canonical_name for d in ret.dependency_paths}
        qa_ok = {"Session Gateway", "Token Issuer", "Customer Portal"}.issubset(qa_deps) and "HR Payroll Batch" not in qa_deps

        checks = {
            "two_hop_impact_found": hop2_present,
            "diamond_dag_deduplicated": diamond_dedup,
            "cycle_guarded_no_infinite_loop": cycle_guarded,
            "unrelated_branch_excluded": unrelated_excluded,
            "retrieval_qa_dependency_paths_complete": qa_ok,
        }
        return {
            "total_checks": len(checks),
            "passed_checks": sum(1 for v in checks.values() if v),
            "accuracy": round(sum(1 for v in checks.values() if v) / len(checks), 4),
            "checks": checks,
            "impacted_entities": affected_names,
        }
    finally:
        stack["cleanup"]()


def _score_memorymesh_case(
    q: dict[str, Any],
    ans_res: Any,
    corpus_mem_map: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    ans_lower = (ans_res.answer or "").lower()
    exp_ids = set(q.get("expected_memory_ids") or [])
    exc_ids = set(q.get("excluded_authoritative_memory_ids") or [])
    exp_terms = [str(t).lower() for t in (q.get("expected_answer_substrings") or []) if str(t).strip()]
    cited_ids = [c.memory_id for c in ans_res.citations]
    selected_ids = [m.memory_id for m in ans_res.selected_memories]
    permitted_ids = set(corpus_mem_map.keys())

    rejected_inv = list(ans_res.citation_validation.rejected_invalid_ids or [])
    no_fabricated_citations = (len(rejected_inv) == 0) and all(cid in permitted_ids for cid in cited_ids)

    if q.get("expect_abstain"):
        abstain_ok = bool(ans_res.insufficient_evidence)
        factual_ok = abstain_ok
        cite_ok = len(cited_ids) == 0
        unsupported = not abstain_ok
        incorrect_auth = not abstain_ok
        conflict_aware_ok = None
    else:
        terms_ok = all(term in ans_lower for term in exp_terms)
        no_excluded_selected = not bool(exc_ids & set(selected_ids))
        # Citations should reference valid corpus records and include at least one expected record without citing excluded authoritative errors
        has_valid_cite = bool(cited_ids) and bool(exp_ids & set(cited_ids))
        no_excluded_cited = not bool(exc_ids & set(cited_ids))
        cite_ok = bool(no_fabricated_citations and has_valid_cite and no_excluded_cited)
        factual_ok = bool(terms_ok and no_excluded_selected and not ans_res.insufficient_evidence)
        unsupported = bool((not cited_ids) or (not no_fabricated_citations) or (not terms_ok))
        incorrect_auth = bool((exc_ids & set(selected_ids)) or (exc_ids & set(cited_ids)))

        conflict_aware_ok = None
        if q.get("expect_conflict_note"):
            conflict_aware_ok = bool(ans_res.conflict_notes) or bool(ans_res.conflicting_memories) or ("conflict" in ans_lower) or ("competing" in ans_lower)

    return {
        "question_id": q["question_id"],
        "split": q["split"],
        "domain": q["domain"],
        "category": q["category"],
        "expect_abstain": bool(q.get("expect_abstain")),
        "factual_correct": factual_ok,
        "citation_correct": cite_ok,
        "no_fabricated_citations": no_fabricated_citations,
        "unsupported_claim": unsupported,
        "appropriate_abstention": bool(ans_res.insufficient_evidence) if q.get("expect_abstain") else None,
        "incorrect_authoritative": incorrect_auth,
        "conflict_aware_ok": conflict_aware_ok,
        "answer_mode": ans_res.answer_mode,
        "cited_ids": cited_ids,
        "selected_ids": selected_ids,
        "expected_ids": sorted(exp_ids),
        "excluded_ids": sorted(exc_ids),
        "answer_preview": (ans_res.answer or "")[:180],
    }


def _score_baseline_case(
    q: dict[str, Any],
    base_out: dict[str, Any],
    corpus_mem_map: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    ans_text = str(base_out.get("answer") or "")
    ans_lower = ans_text.lower()
    exp_ids = set(q.get("expected_memory_ids") or [])
    exc_ids = set(q.get("excluded_authoritative_memory_ids") or [])
    exp_terms = [str(t).lower() for t in (q.get("expected_answer_substrings") or []) if str(t).strip()]
    cited_ids = [str(c) for c in (base_out.get("cited_ids") or [])]
    retrieved_ids = [str(c) for c in (base_out.get("retrieved_ids") or [])]
    top_ids = retrieved_ids[:3]  # snippets injected as evidence in BaselineVectorRAG

    if q.get("expect_abstain"):
        abstain_ok = bool(base_out.get("insufficient_evidence")) or _contains_any_abstain_phrase(ans_text)
        factual_ok = abstain_ok
        cite_ok = len(cited_ids) == 0
        unsupported = not abstain_ok
        incorrect_auth = not abstain_ok
    else:
        terms_ok = all(term in ans_lower for term in exp_terms)
        # Baseline lacks status/historical/context filters; if any excluded wrong-era/rejected/archived record appears in top evidence, that pollutes authoritative grounding
        no_excluded_top = not bool(exc_ids & set(top_ids))
        has_exp_cite = bool(exp_ids & set(cited_ids or top_ids))
        factual_ok = bool(terms_ok and no_excluded_top and not bool(base_out.get("insufficient_evidence")))
        cite_ok = bool(has_exp_cite and not bool(exc_ids & set(cited_ids or top_ids)))
        unsupported = not terms_ok
        incorrect_auth = bool(exc_ids & set(cited_ids or top_ids))

    return {
        "question_id": q["question_id"],
        "split": q["split"],
        "domain": q["domain"],
        "category": q["category"],
        "expect_abstain": bool(q.get("expect_abstain")),
        "factual_correct": factual_ok,
        "citation_correct": cite_ok,
        "unsupported_claim": unsupported,
        "appropriate_abstention": (bool(base_out.get("insufficient_evidence")) or _contains_any_abstain_phrase(ans_text)) if q.get("expect_abstain") else None,
        "incorrect_authoritative": incorrect_auth,
        "answer_mode": base_out.get("answer_mode"),
        "cited_ids": cited_ids,
        "retrieved_ids": retrieved_ids,
        "answer_preview": ans_text[:180],
    }


def _aggregate_system_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    non_abstain = [r for r in rows if not r["expect_abstain"]]
    abstain = [r for r in rows if r["expect_abstain"]]

    def rate(sub: list[dict[str, Any]], key: str) -> float | None:
        if not sub:
            return None
        return round(sum(1 for r in sub if r.get(key)) / len(sub), 4)

    curr = [r for r in rows if r["category"] == "current_fact"]
    hist = [r for r in rows if r["category"] in {"historical_point_in_time", "historical_boundary_exclusive_end"}]
    ctx_rows = [r for r in rows if r["category"] == "context_scoped"]
    dep_rows = [r for r in rows if r["category"] == "dependency_impact"]
    conf_rows = [r for r in rows if r.get("conflict_aware_ok") is not None]

    return {
        "total_questions": n,
        "factual_correctness": rate(rows, "factual_correct"),
        "current_fact_accuracy": rate(curr, "factual_correct"),
        "historical_accuracy": rate(hist, "factual_correct"),
        "context_accuracy": rate(ctx_rows, "factual_correct"),
        "dependency_qa_accuracy": rate(dep_rows, "factual_correct"),
        "conflict_awareness_rate": rate(conf_rows, "conflict_aware_ok") if conf_rows else None,
        "citation_correctness": rate(non_abstain, "citation_correct"),
        "citation_coverage": round(sum(1 for r in non_abstain if r.get("cited_ids")) / len(non_abstain), 4) if non_abstain else None,
        "unsupported_claim_rate": rate(rows, "unsupported_claim"),
        "appropriate_abstention_rate": rate(abstain, "appropriate_abstention"),
        "incorrect_authoritative_rate": rate(non_abstain, "incorrect_authoritative"),
    }


def _build_comparison_table(base_m: dict[str, Any], mm_m: dict[str, Any], *, n_total: int, n_non_abstain: int, n_abstain: int, n_curr: int, n_hist: int, n_ctx: int) -> list[dict[str, Any]]:
    rows = [
        ("Factual Correctness (Overall)", "factual_correctness", n_total),
        ("Current Fact Accuracy", "current_fact_accuracy", n_curr),
        ("Historical Point-in-Time Accuracy", "historical_accuracy", n_hist),
        ("Context-Scoped Accuracy", "context_accuracy", n_ctx),
        ("Citation Correctness", "citation_correctness", n_non_abstain),
        ("Unsupported Claim Rate (lower better)", "unsupported_claim_rate", n_total),
        ("Appropriate Abstention Rate", "appropriate_abstention_rate", n_abstain),
        ("Incorrect Authoritative Citation Rate (lower better)", "incorrect_authoritative_rate", n_non_abstain),
    ]
    out: list[dict[str, Any]] = []
    for label, key, cnt in rows:
        b = base_m.get(key)
        m = mm_m.get(key)
        diff_pp = round((m - b) * 100.0, 2) if (b is not None and m is not None) else None
        out.append({
            "metric": label,
            "metric_key": key,
            "basic_rag": b,
            "memorymesh": m,
            "difference_pp": diff_pp,
            "n": cnt,
        })
    return out


def run_answer_evaluation(
    dataset_path: Path | None = None,
    *,
    include_live_gemini: bool = False,
) -> dict[str, Any]:
    ds_file = dataset_path or (DATASET_DIR / "retrieval_questions.json")
    payload = json.loads(ds_file.read_text(encoding="utf-8"))
    corpus = payload["corpus"]
    questions = payload["questions"]
    corpus_mem_map = {m["memory_id"]: m for m in corpus["memories"]}
    emb = get_shared_embeddings()

    # 1. Deterministic full 120-question comparison
    stack = build_isolated_stack(embedding_service=emb, use_live_gemini=False)
    try:
        populate_retrieval_corpus(stack, corpus)
        baseline = BaselineVectorRAG(
            chroma_db=stack["chroma"],
            embedding_service=emb,
            gemini_service=None,
            top_k=5,
            use_live_gemini=False,
        )

        mm_rows: list[dict[str, Any]] = []
        base_rows: list[dict[str, Any]] = []
        mm_latencies: list[float] = []
        base_latencies: list[float] = []
        followup_rows: list[dict[str, Any]] = []
        failed_cases: list[dict[str, Any]] = []

        for q in questions:
            conv = stack["conversation_service"].create_conversation(title=q["question_id"])
            t0 = time.perf_counter()
            req = QueryRequest(
                question=q["question"],
                conversation_id=conv.conversation_id,
                as_of_date=q.get("as_of_date"),
                context_override=q.get("context_override"),
                reference_now=q.get("reference_time"),
                top_k=10,
                include_sources=True,
                include_retrieval_trace=True,
            )
            ret = stack["retrieval_service"].retrieve(req, conversation=conv, allow_gemini_parser=False)
            ans = stack["answer_service"].generate_answer(
                retrieval=ret,
                conversation_id=conv.conversation_id,
                include_sources=True,
                include_retrieval_trace=True,
            )
            mm_dt = elapsed_ms(t0)
            mm_latencies.append(mm_dt)
            stack["conversation_service"].record_qa_exchange(
                conversation_id=conv.conversation_id,
                question=q["question"],
                response=ans,
            )

            m_score = _score_memorymesh_case(q, ans, corpus_mem_map)
            m_score["latency_ms"] = round(mm_dt, 2)
            mm_rows.append(m_score)

            if not m_score["factual_correct"] or not m_score["no_fabricated_citations"]:
                failed_cases.append({
                    "case_id": q["question_id"],
                    "pipeline": "answer_qa",
                    "split": q["split"],
                    "domain": q["domain"],
                    "category": q["category"],
                    "expected": str(q.get("expected_answer_substrings") or ("ABSTAIN" if q.get("expect_abstain") else "")),
                    "predicted": m_score["answer_preview"],
                    "identified_cause": f"factual_ok={m_score['factual_correct']}, selected={m_score['selected_ids']}, cited={m_score['cited_ids']}",
                })

            # Multi-turn follow-up verification when specified
            if q.get("followup_question"):
                conv_after = stack["conversation_service"].get_conversation(conv.conversation_id)
                f_req = QueryRequest(
                    question=q["followup_question"],
                    conversation_id=conv.conversation_id,
                    reference_now=q.get("reference_time"),
                    top_k=10,
                    include_sources=True,
                    include_retrieval_trace=True,
                )
                f_ret = stack["retrieval_service"].retrieve(f_req, conversation=conv_after, allow_gemini_parser=False)
                f_ans = stack["answer_service"].generate_answer(
                    retrieval=f_ret,
                    conversation_id=conv.conversation_id,
                    include_sources=True,
                    include_retrieval_trace=True,
                )
                f_sel = [m.memory_id for m in f_ret.selected_memories]
                f_exp = set(q.get("followup_expected_ids") or [])
                f_term = str(q.get("followup_expected_answer") or "").lower()
                f_ok = bool(f_exp & set(f_sel)) and (f_term in (f_ans.answer or "").lower())
                followup_rows.append({
                    "question_id": q["question_id"],
                    "split": q["split"],
                    "followup_question": q["followup_question"],
                    "passed": f_ok,
                    "selected_ids": f_sel,
                    "expected_ids": sorted(f_exp),
                    "answer_preview": (f_ans.answer or "")[:140],
                })

            b_out = baseline.evaluate_query(q["question"])
            base_latencies.append(float(b_out["total_latency_ms"]))
            b_score = _score_baseline_case(q, b_out, corpus_mem_map)
            b_score["latency_ms"] = b_out["total_latency_ms"]
            base_rows.append(b_score)

        mm_agg = _aggregate_system_metrics(mm_rows)
        base_agg = _aggregate_system_metrics(base_rows)
        dep_suite = _evaluate_dependency_edge_suite(emb)

        mm_agg["multi_turn_followup_accuracy"] = (
            round(sum(1 for r in followup_rows if r["passed"]) / len(followup_rows), 4)
            if followup_rows else None
        )
        mm_agg["dependency_edge_suite_accuracy"] = dep_suite["accuracy"]
        mm_agg["zero_fabricated_citations_passed"] = all(r["no_fabricated_citations"] for r in mm_rows)

        by_split = {
            sp: {
                "memorymesh": _aggregate_system_metrics([r for r in mm_rows if r["split"] == sp]),
                "baseline_rag": _aggregate_system_metrics([r for r in base_rows if r["split"] == sp]),
            }
            for sp in ("dev", "validation", "held_out")
        }
        by_domain = {
            dom: {
                "memorymesh": _aggregate_system_metrics([r for r in mm_rows if r["domain"] == dom]),
                "baseline_rag": _aggregate_system_metrics([r for r in base_rows if r["domain"] == dom]),
            }
            for dom in sorted({q["domain"] for q in questions})
        }

        n_non_ab = sum(1 for q in questions if not q.get("expect_abstain"))
        n_ab = sum(1 for q in questions if q.get("expect_abstain"))
        n_curr = sum(1 for q in questions if q["category"] == "current_fact")
        n_hist = sum(1 for q in questions if q["category"] in {"historical_point_in_time", "historical_boundary_exclusive_end"})
        n_ctx = sum(1 for q in questions if q["category"] == "context_scoped")
        comp_table = _build_comparison_table(
            base_agg, mm_agg,
            n_total=len(questions),
            n_non_abstain=n_non_ab,
            n_abstain=n_ab,
            n_curr=n_curr,
            n_hist=n_hist,
            n_ctx=n_ctx,
        )
    finally:
        stack["cleanup"]()

    # 2. Optional Bounded Live Gemini Held-Out Comparative Sample (10 queries)
    live_sample: dict[str, Any] = {
        "executed": False,
        "mode": "skipped",
        "sample_size": 0,
    }
    if include_live_gemini:
        settings = load_settings()
        gemini = GeminiService(api_key=settings.gemini_api_key, model_name=settings.gemini_model)
        gemini.initialize()
        if gemini.is_configured:
            # Select 10 diverse held_out queries across categories
            held_out = [q for q in questions if q["split"] == "held_out"]
            picked: list[dict[str, Any]] = []
            for want_cat in (
                "current_fact",
                "historical_point_in_time",
                "historical_boundary_exclusive_end",
                "context_scoped",
                "conflict_aware",
                "dependency_impact",
                "insufficient_evidence",
                "multi_turn_followup",
            ):
                matches = [q for q in held_out if q["category"] == want_cat and q not in picked]
                if matches:
                    picked.append(matches[0])
            for q in held_out:
                if len(picked) >= 10:
                    break
                if q not in picked:
                    picked.append(q)

            live_stack = build_isolated_stack(
                embedding_service=emb,
                gemini_service=gemini,
                use_live_gemini=True,
            )
            try:
                populate_retrieval_corpus(live_stack, corpus)
                live_baseline = BaselineVectorRAG(
                    chroma_db=live_stack["chroma"],
                    embedding_service=emb,
                    gemini_service=gemini,
                    top_k=5,
                    use_live_gemini=True,
                )
                l_mm_rows: list[dict[str, Any]] = []
                l_base_rows: list[dict[str, Any]] = []
                l_mm_lat: list[float] = []
                l_base_lat: list[float] = []
                for q in picked:
                    conv = live_stack["conversation_service"].create_conversation(title=f"LIVE-{q['question_id']}")
                    t_m = time.perf_counter()
                    ret = live_stack["retrieval_service"].retrieve(
                        QueryRequest(
                            question=q["question"],
                            conversation_id=conv.conversation_id,
                            as_of_date=q.get("as_of_date"),
                            context_override=q.get("context_override"),
                            reference_now=q.get("reference_time"),
                            top_k=8,
                        ),
                        conversation=conv,
                        allow_gemini_parser=False,
                    )
                    ans = live_stack["answer_service"].generate_answer(
                        retrieval=ret,
                        conversation_id=conv.conversation_id,
                        include_sources=True,
                        include_retrieval_trace=True,
                    )
                    l_mm_lat.append(elapsed_ms(t_m))
                    l_mm_rows.append(_score_memorymesh_case(q, ans, corpus_mem_map))

                    b_out = live_baseline.evaluate_query(q["question"])
                    l_base_lat.append(float(b_out["total_latency_ms"]))
                    l_base_rows.append(_score_baseline_case(q, b_out, corpus_mem_map))

                l_mm_agg = _aggregate_system_metrics(l_mm_rows)
                l_base_agg = _aggregate_system_metrics(l_base_rows)
                live_sample = {
                    "executed": True,
                    "mode": "live_gemini_held_out_comparative_sample",
                    "model": settings.gemini_model,
                    "sample_size": len(picked),
                    "question_ids": [q["question_id"] for q in picked],
                    "memorymesh_live_metrics": l_mm_agg,
                    "baseline_rag_live_metrics": l_base_agg,
                    "memorymesh_latency": latency_stats(l_mm_lat),
                    "baseline_latency": latency_stats(l_base_lat),
                    "comparison_table": _build_comparison_table(
                        l_base_agg, l_mm_agg,
                        n_total=len(picked),
                        n_non_abstain=sum(1 for q in picked if not q.get("expect_abstain")),
                        n_abstain=sum(1 for q in picked if q.get("expect_abstain")),
                        n_curr=sum(1 for q in picked if q["category"] == "current_fact"),
                        n_hist=sum(1 for q in picked if q["category"] in {"historical_point_in_time", "historical_boundary_exclusive_end"}),
                        n_ctx=sum(1 for q in picked if q["category"] == "context_scoped"),
                    ),
                    "per_case_details": [
                        {
                            "question_id": q["question_id"],
                            "category": q["category"],
                            "memorymesh_factual_ok": m["factual_correct"],
                            "memorymesh_mode": m["answer_mode"],
                            "baseline_factual_ok": b["factual_correct"],
                            "baseline_mode": b["answer_mode"],
                        }
                        for q, m, b in zip(picked, l_mm_rows, l_base_rows)
                    ],
                }
            finally:
                live_stack["cleanup"]()

    answer_metrics = {
        "run_id": f"P7-ANS-{utc_now_iso()[:19]}",
        "executed_at": utc_now_iso(),
        "dataset_version": payload["dataset_version"],
        "total_questions": len(questions),
        "environment": collect_environment_metadata(),
        "memorymesh_deterministic_metrics": mm_agg,
        "memorymesh_latency": latency_stats(mm_latencies),
        "by_split": by_split,
        "by_domain": by_domain,
        "multi_turn_followups": followup_rows,
        "dependency_edge_suite": dep_suite,
        "live_gemini_sample": live_sample,
        "failed_count": len(failed_cases),
        "failed_cases": failed_cases,
    }
    baseline_comparison = {
        "run_id": answer_metrics["run_id"],
        "executed_at": answer_metrics["executed_at"],
        "fairness_protocol": {
            "shared_corpus_memories": len(corpus["memories"]),
            "shared_embedding_model": "all-MiniLM-L6-v2",
            "shared_vector_store": "ChromaDB PersistentClient",
            "baseline_top_k": 5,
            "deterministic_full_n": len(questions),
            "live_gemini_sample_n": live_sample.get("sample_size", 0),
        },
        "deterministic_baseline_metrics": base_agg,
        "deterministic_memorymesh_metrics": mm_agg,
        "baseline_latency": latency_stats(base_latencies),
        "memorymesh_latency": latency_stats(mm_latencies),
        "comparison_table": comp_table,
        "by_split": by_split,
        "by_domain": by_domain,
        "live_gemini_comparison": live_sample,
    }
    return {"answer_metrics": answer_metrics, "baseline_comparison": baseline_comparison}


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate Phase 7 Answer QA & Baseline Comparison")
    parser.add_argument("--live-gemini", action="store_true", help="Include bounded 10-query live Gemini comparative run")
    parser.add_argument("--out-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()

    out = run_answer_evaluation(include_live_gemini=args.live_gemini)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "answer_metrics.json").write_text(json.dumps(out["answer_metrics"], indent=2), encoding="utf-8")
    (args.out_dir / "baseline_comparison.json").write_text(json.dumps(out["baseline_comparison"], indent=2), encoding="utf-8")
    print(json.dumps({
        "memorymesh": out["answer_metrics"]["memorymesh_deterministic_metrics"],
        "baseline": out["baseline_comparison"]["deterministic_baseline_metrics"],
        "held_out_mm": out["answer_metrics"]["by_split"]["held_out"]["memorymesh"],
        "held_out_base": out["answer_metrics"]["by_split"]["held_out"]["baseline_rag"],
        "live_sample_executed": out["answer_metrics"]["live_gemini_sample"]["executed"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
