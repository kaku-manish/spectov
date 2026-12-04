"""Phase 7 Per-Stage Latency, Cold vs Warm, Scalability (100..2500) & Concurrency Load Evaluation."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import time
from typing import Any
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.database.chroma_db import ChromaDatabase
from backend.engines.extraction import ExtractionEngine
from backend.main import create_app
from backend.models.decision import DecisionApplyRequest
from backend.models.entity import DependencyCreateRequest
from backend.models.memory import MemoryCreateRequest, MemoryStatus
from backend.models.query import QueryRequest
from backend.models.reasoning import ReasoningEvaluateRequest
from backend.models.source import SourceCreateRequest
from backend.scripts.evaluate_retrieval import populate_retrieval_corpus
from backend.scripts.phase7_common import (
    DATASET_DIR,
    RESULTS_DIR,
    build_isolated_stack,
    collect_environment_metadata,
    get_process_rss_mb,
    get_shared_embeddings,
    latency_stats,
)
from backend.services.embedding_service import EmbeddingService
from backend.services.gemini_service import GeminiService
from backend.utils.status_helpers import elapsed_ms, utc_now_iso


def _profile_cold_and_warm_stages(emb: EmbeddingService) -> dict[str, Any]:
    """Measure cold-start overhead separately from warmed-up steady-state stage latencies (N=25)."""
    # 1. Cold start embedding model load (dedicated non-shared instance)
    cold_t0 = time.perf_counter()
    cold_emb = EmbeddingService(model_name=emb.model_name, device="cpu", expected_dimension=384)
    cold_emb.initialize()
    cold_model_load_ms = elapsed_ms(cold_t0)

    cold_stack = build_isolated_stack(embedding_service=cold_emb)
    try:
        cold_stack["source_service"].create_source(
            SourceCreateRequest(
                source_id="SRC-COLD",
                source_name="CMDB",
                source_type="Official database",
                reliability_score=0.95,
                verified=True,
            )
        )
        cold_stack["memory_service"].create_memory(
            MemoryCreateRequest(
                entity="Cold Gateway",
                entity_type="infrastructure",
                property="python_version",
                value="3.12",
                raw_text="Cold Gateway uses Python 3.12 in production.",
                source_id="SRC-COLD",
                context={"environment": "production"},
                status=MemoryStatus.CURRENT,
            )
        )
        c_q0 = time.perf_counter()
        vec = cold_emb.embed_text("What python version does Cold Gateway use?")
        cold_stack["chroma"].query_similar(embedding=vec, top_k=5)
        cold_first_vector_query_ms = elapsed_ms(c_q0)

        c_r0 = time.perf_counter()
        ret = cold_stack["retrieval_service"].retrieve(
            QueryRequest(question="What python version does Cold Gateway use?", top_k=5),
            allow_gemini_parser=False,
        )
        cold_stack["answer_service"].generate_answer(retrieval=ret, conversation_id="CNV-COLD")
        cold_first_qa_ms = elapsed_ms(c_r0)
    finally:
        cold_stack["cleanup"]()

    # 2. Warm steady-state stage breakdown (N=25 after warmup)
    warm_stack = build_isolated_stack(embedding_service=emb)
    try:
        payload = json.loads((DATASET_DIR / "retrieval_questions.json").read_text(encoding="utf-8"))
        populate_retrieval_corpus(warm_stack, payload["corpus"])

        mock_gem = MagicMock(spec=GeminiService)
        mock_gem.is_configured = True
        mock_gem.extract_structured_json.return_value = json.dumps({
            "facts": [{
                "entity": "Gateway Node K1",
                "entity_type": "infrastructure",
                "property": "python_version",
                "value": "3.13",
                "context": {"environment": "production"},
                "valid_from": "2026-10-01",
                "temporal_expression": "2026-10-01",
                "temporal_precision": "day",
                "assertion_type": "affirmed",
                "raw_text": "Gateway Node K1 migrated to Python 3.13 in production on 2026-10-01.",
                "evidence_text": "Gateway Node K1 migrated to Python 3.13",
            }],
            "relationships": [],
        })
        ext_engine = ExtractionEngine(
            gemini_service=mock_gem,
            property_engine=warm_stack["prop_engine"],
            context_engine=warm_stack["ctx_engine"],
            temporal_engine=warm_stack["temp_engine"],
        )

        # Pick 1 existing entity for reasoning/resolution profiling
        sample_mem = payload["corpus"]["memories"][1]
        warm_stack["entity_repo"].create(
            entity_id="ENT-BENCH-TMP",
            canonical_name="Bench App Server",
            normalized_name="bench app server",
            entity_type="infrastructure",
            aliases=[],
            normalized_aliases=[],
            description=None,
            created_at="2026-01-01T00:00:00Z",
        )
        warm_stack["memory_service"].create_memory(
            MemoryCreateRequest(
                entity="Bench App Server",
                entity_type="infrastructure",
                property="python_version",
                value="3.11",
                raw_text="Bench App Server runs Python 3.11 in production.",
                source_id=payload["corpus"]["sources"][0]["source_id"],
                context={"environment": "production"},
                status=MemoryStatus.CURRENT,
            )
        )

        # Warmup once
        _ = emb.embed_text("warmup embedding")
        _ = warm_stack["retrieval_service"].retrieve(
            QueryRequest(question=payload["questions"][0]["question"], top_k=5),
            allow_gemini_parser=False,
        )

        timings: dict[str, list[float]] = {
            "extraction_mocked": [],
            "entity_resolution": [],
            "embedding_single": [],
            "chroma_search": [],
            "graph_traversal": [],
            "contradiction_and_decision": [],
            "decision_apply_transaction": [],
            "retrieval_pipeline": [],
            "answer_generation": [],
            "end_to_end_ingestion": [],
            "end_to_end_qa": [],
        }

        iterations = 25
        for i in range(iterations):
            q_obj = payload["questions"][i % len(payload["questions"])]
            src_id = payload["corpus"]["sources"][0]["source_id"]

            t_ext = time.perf_counter()
            _ = ext_engine.extract(
                "Gateway Node K1 migrated to Python 3.13 in production on 2026-10-01.",
                effective_date="2026-12-01",
            )
            dt_ext = elapsed_ms(t_ext)
            timings["extraction_mocked"].append(dt_ext)

            t_er = time.perf_counter()
            _ = warm_stack["reasoning_service"]._entity_resolver.resolve("Bench App Server", entity_type="infrastructure")  # type: ignore[attr-defined]
            timings["entity_resolution"].append(elapsed_ms(t_er))

            t_emb = time.perf_counter()
            qvec = emb.embed_text(q_obj["question"])
            timings["embedding_single"].append(elapsed_ms(t_emb))

            t_chr = time.perf_counter()
            _ = warm_stack["chroma"].query_similar(embedding=qvec, top_k=8)
            timings["chroma_search"].append(elapsed_ms(t_chr))

            t_grp = time.perf_counter()
            _ = warm_stack["memory_repo"].list_memories(limit=50)
            timings["graph_traversal"].append(elapsed_ms(t_grp))

            t_reason = time.perf_counter()
            dec = warm_stack["reasoning_service"].evaluate_claim(
                ReasoningEvaluateRequest(
                    entity=f"Perf Service {i}",
                    entity_type="infrastructure",
                    property="python_version",
                    value=f"3.{10 + (i % 4)}",
                    context={"environment": "production", "slot": f"s{i}"},
                    source_id=src_id,
                    raw_text=f"Perf Service {i} uses Python 3.{10 + (i % 4)}.",
                    reference_now="2026-12-01T10:00:00Z",
                )
            )
            dt_reason = elapsed_ms(t_reason)
            timings["contradiction_and_decision"].append(dt_reason)

            t_apply = time.perf_counter()
            _ = warm_stack["resolution_service"].apply_decision_object(
                dec,
                DecisionApplyRequest(selected_action=dec.recommended_action, confirm_replace=True, reason="perf bench"),
            )
            dt_apply = elapsed_ms(t_apply)
            timings["decision_apply_transaction"].append(dt_apply)
            timings["end_to_end_ingestion"].append(dt_ext + dt_reason + dt_apply)

            t_ret = time.perf_counter()
            ret = warm_stack["retrieval_service"].retrieve(
                QueryRequest(
                    question=q_obj["question"],
                    as_of_date=q_obj.get("as_of_date"),
                    context_override=q_obj.get("context_override"),
                    reference_now=q_obj.get("reference_time"),
                    top_k=8,
                ),
                allow_gemini_parser=False,
            )
            dt_ret = elapsed_ms(t_ret)
            timings["retrieval_pipeline"].append(dt_ret)

            t_ans = time.perf_counter()
            _ = warm_stack["answer_service"].generate_answer(
                retrieval=ret,
                conversation_id=f"CNV-PERF-{i}",
                include_sources=True,
                include_retrieval_trace=True,
            )
            dt_ans = elapsed_ms(t_ans)
            timings["answer_generation"].append(dt_ans)
            timings["end_to_end_qa"].append(dt_ret + dt_ans)

        return {
            "cold_start": {
                "embedding_model_load_ms": round(cold_model_load_ms, 2),
                "first_vector_query_ms": round(cold_first_vector_query_ms, 2),
                "first_qa_execution_ms": round(cold_first_qa_ms, 2),
            },
            "warm_steady_state_n25": {k: latency_stats(v) for k, v in timings.items()},
        }
    finally:
        warm_stack["cleanup"]()


def _profile_scalability_tiers(emb: EmbeddingService, tiers: list[int]) -> list[dict[str, Any]]:
    """Evaluate memory ingestion, vector indexing throughput, and search/retrieval latencies at 100..2500 memories."""
    rows: list[dict[str, Any]] = []
    for n_rec in tiers:
        stack = build_isolated_stack(embedding_service=emb)
        try:
            stack["source_service"].create_source(
                SourceCreateRequest(
                    source_id="SRC-SCALE",
                    source_name="Scale Bench",
                    source_type="Official database",
                    reliability_score=0.9,
                    verified=True,
                )
            )
            # 1. Measure genuine single-record ingestion + vector indexing throughput cleanly over 25 records
            sample_n = min(25, n_rec)
            t_single0 = time.perf_counter()
            for idx in range(sample_n):
                ent = f"Scale Entity {idx // 5}"
                prop = "python_version" if idx % 2 == 0 else "database_version"
                val = f"3.{8 + (idx % 6)}" if prop == "python_version" else f"16.{idx % 5}"
                raw = f"{ent} runs {prop} {val} in tier_{idx % 4}."
                _ = stack["memory_service"].create_memory(
                    MemoryCreateRequest(
                        entity=ent,
                        entity_type="infrastructure",
                        property=prop,
                        value=val,
                        raw_text=raw,
                        source_id="SRC-SCALE",
                        context={"environment": f"env_{idx % 4}"},
                        status=MemoryStatus.CURRENT,
                    )
                )
            single_ingest_dt_s = max(0.001, (elapsed_ms(t_single0) / 1000.0))

            # 2. Fast batch populate remaining records directly into graph state + batch Chroma upsert
            created_ents = {
                e.canonical_name: e.entity_id
                for e in stack["entity_repo"].list_entities(limit=500)[0]
            }
            texts_to_index: list[str] = []
            ids_to_index: list[str] = []
            metas_to_index: list[dict[str, Any]] = []
            for idx in range(sample_n, n_rec):
                ent = f"Scale Entity {idx // 5}"
                if ent not in created_ents:
                    eid = f"ENT-SC-{idx // 5:04d}"
                    stack["entity_repo"].create(
                        entity_id=eid,
                        canonical_name=ent,
                        normalized_name=ent.lower(),
                        entity_type="infrastructure",
                        aliases=[],
                        normalized_aliases=[],
                        description=None,
                        created_at="2026-01-01T00:00:00Z",
                    )
                    created_ents[ent] = eid
                prop = "python_version" if idx % 2 == 0 else "database_version"
                val = f"3.{8 + (idx % 6)}" if prop == "python_version" else f"16.{idx % 5}"
                raw = f"{ent} runs {prop} {val} in tier_{idx % 4}."
                mid = f"MEM-SC-{idx:05d}"
                stack["memory_repo"].create({
                    "memory_id": mid,
                    "entity_id": created_ents[ent],
                    "source_id": "SRC-SCALE",
                    "context_id": f"CTX-TIER-{idx % 4}",
                    "context_name": json.dumps({"environment": f"env_{idx % 4}"}),
                    "context_type": "structured",
                    "normalized_key": json.dumps({"environment": f"env_{idx % 4}"}),
                    "context_json": json.dumps({"environment": f"env_{idx % 4}"}),
                    "context_description": "scale tier",
                    "property": prop,
                    "value": val,
                    "data_type": "string",
                    "raw_text": raw,
                    "confidence": 0.9,
                    "valid_from": "2026-01-01",
                    "valid_until": None,
                    "recorded_at": "2026-06-01T00:00:00Z",
                    "updated_at": None,
                    "status": "current",
                    "version": 1,
                    "tags": [],
                    "metadata_json": "{}",
                    "vector_status": "indexed",
                    "event_id": f"EVT-SC-{idx:05d}",
                    "event_action": "CREATED",
                    "event_reason": "scale bench seed",
                    "new_state_json": "{}",
                })
                ids_to_index.append(mid)
                texts_to_index.append(raw)
                metas_to_index.append({"memory_id": mid, "entity_name": ent, "property": prop, "value": val, "status": "current"})

            # Batch vector index remaining records cleanly
            vec_dt_s = 0.0
            col = stack["chroma"].ensure_collection()
            if texts_to_index:
                t_vec0 = time.perf_counter()
                batch_sz = 256
                for off in range(0, len(texts_to_index), batch_sz):
                    b_txt = texts_to_index[off : off + batch_sz]
                    b_ids = ids_to_index[off : off + batch_sz]
                    b_meta = metas_to_index[off : off + batch_sz]
                    b_emb = emb.embed_batch(b_txt)
                    col.upsert(ids=b_ids, embeddings=b_emb, documents=b_txt, metadatas=b_meta)
                vec_dt_s = max(0.001, elapsed_ms(t_vec0) / 1000.0)

            # Profile 15 semantic queries, 15 graph list/entity lookups, and 15 full retrieval queries
            sem_lats: list[float] = []
            grp_lats: list[float] = []
            ret_lats: list[float] = []
            for q_i in range(15):
                target_ent = f"Scale Entity {(q_i * 7) % max(1, n_rec // 5)}"
                q_str = f"What runtime does {target_ent} use?"
                t_s = time.perf_counter()
                qv = emb.embed_text(q_str)
                _ = stack["chroma"].query_similar(embedding=qv, top_k=8)
                sem_lats.append(elapsed_ms(t_s))

                t_g = time.perf_counter()
                _ = stack["memory_repo"].list_memories(search=target_ent, limit=25)
                grp_lats.append(elapsed_ms(t_g))

                t_r = time.perf_counter()
                _ = stack["retrieval_service"].retrieve(
                    QueryRequest(question=q_str, top_k=5),
                    allow_gemini_parser=False,
                )
                ret_lats.append(elapsed_ms(t_r))

            rows.append({
                "dataset_size": n_rec,
                "chroma_vector_count": int(col.count()) if col is not None else len(stack["state"].memories),
                "single_ingest_throughput_rec_per_s": round(sample_n / single_ingest_dt_s, 2),
                "batch_vector_index_throughput_rec_per_s": round(len(texts_to_index) / vec_dt_s, 2) if texts_to_index else round(sample_n / single_ingest_dt_s, 2),
                "semantic_search_latency": latency_stats(sem_lats),
                "graph_entity_query_latency": latency_stats(grp_lats),
                "retrieval_pipeline_latency": latency_stats(ret_lats),
                "process_rss_mb": get_process_rss_mb(),
            })
        finally:
            stack["cleanup"]()
    return rows


def _run_concurrent_load_test(emb: EmbeddingService, user_tiers: list[int], reqs_per_tier: int) -> list[dict[str, Any]]:
    """Run concurrent HTTP load tests across 1, 5, 10, 20 simulated users over seeded FastAPI TestClient."""
    payload = json.loads((DATASET_DIR / "retrieval_questions.json").read_text(encoding="utf-8"))
    stack = build_isolated_stack(embedding_service=emb)
    tiers_out: list[dict[str, Any]] = []
    try:
        populate_retrieval_corpus(stack, payload["corpus"])
        app = create_app(stack["settings"])

        endpoints = [
            ("GET", "/api/memory/all", None),
            ("GET", "/api/graph", None),
            ("POST", "/api/search/semantic", {"query": "Gateway runtime version", "top_k": 5}),
            ("POST", "/api/reasoning/evaluate", {
                "entity": payload["corpus"]["entities"][0]["canonical_name"],
                "entity_type": "infrastructure",
                "property": payload["corpus"]["memories"][1]["property"],
                "value": "bench-test-v9",
                "source_id": payload["corpus"]["sources"][0]["source_id"],
                "raw_text": "Benchmark concurrency test statement.",
            }),
            ("POST", "/api/query", {"question": payload["questions"][0]["question"], "top_k": 5}),
        ]

        with TestClient(app) as client:
            # Wire seeded isolated stack onto FastAPI app.state cleanly
            app.state.chroma_db = stack["chroma"]
            app.state.embedding_service = stack["embeddings"]
            app.state.entity_repository = stack["entity_repo"]
            app.state.source_repository = stack["source_repo"]
            app.state.memory_repository = stack["memory_repo"]
            app.state.conflict_repository = stack["conflict_repo"]
            app.state.decision_repository = stack["decision_repo"]
            app.state.graph_repository = stack["graph_repo"]
            app.state.entity_service = stack["entity_service"]
            app.state.source_service = stack["source_service"]
            app.state.memory_service = stack["memory_service"]
            app.state.graph_service = stack["graph_service"]
            app.state.reasoning_service = stack["reasoning_service"]
            app.state.resolution_service = stack["resolution_service"]
            app.state.retrieval_service = stack["retrieval_service"]
            app.state.answer_generation_service = stack["answer_service"]
            app.state.semantic_search_service = stack["semantic_service"]
            app.state.conversation_service = stack["conversation_service"]
            app.state.vector_index_service = stack["vector_service"]
            app.state.policy_service = stack["policy_service"]

            # Warmup request
            _ = client.get("/api/memory/all")

            def _fire(idx: int) -> tuple[str, int, float]:
                method, path, body = endpoints[idx % len(endpoints)]
                t0 = time.perf_counter()
                try:
                    if method == "GET":
                        res = client.get(path)
                    else:
                        res = client.post(path, json=body)
                    return path, res.status_code, elapsed_ms(t0)
                except Exception:
                    return path, 500, elapsed_ms(t0)

            for users in user_tiers:
                latencies: list[float] = []
                per_ep: dict[str, list[float]] = {ep[1]: [] for ep in endpoints}
                errors = 0
                wall_t0 = time.perf_counter()
                with ThreadPoolExecutor(max_workers=users) as pool:
                    futures = [pool.submit(_fire, i) for i in range(reqs_per_tier)]
                    for fut in as_completed(futures):
                        ep_path, code, dt = fut.result()
                        latencies.append(dt)
                        per_ep[ep_path].append(dt)
                        if code >= 400:
                            errors += 1
                wall_s = max(0.001, time.perf_counter() - wall_t0)
                stats = latency_stats(latencies)
                tiers_out.append({
                    "concurrent_users": users,
                    "total_requests": reqs_per_tier,
                    "wall_time_s": round(wall_s, 3),
                    "requests_per_second": round(reqs_per_tier / wall_s, 2),
                    "error_count": errors,
                    "error_rate": round(errors / reqs_per_tier, 4),
                    "latency": stats,
                    "per_endpoint_mean_ms": {
                        k: round(sum(v) / len(v), 2) if v else 0.0
                        for k, v in per_ep.items()
                    },
                })
    finally:
        stack["cleanup"]()
    return tiers_out


def run_performance_evaluation(config_path: Path | None = None) -> dict[str, Any]:
    cfg_file = config_path or (DATASET_DIR / "performance_cases.json")
    cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
    emb = get_shared_embeddings()

    stages = _profile_cold_and_warm_stages(emb)
    scalability = _profile_scalability_tiers(emb, list(cfg["scalability_tiers"]))
    concurrency = _run_concurrent_load_test(
        emb,
        list(cfg["concurrency_users"]),
        int(cfg["load_requests_per_tier"]),
    )
    return {
        "run_id": f"P7-PERF-{utc_now_iso()[:19]}",
        "executed_at": utc_now_iso(),
        "environment": collect_environment_metadata(),
        "stage_profiling": stages,
        "scalability_tiers": scalability,
        "concurrency_load_test": concurrency,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate Phase 7 Latency, Scalability & Concurrency")
    parser.add_argument("--out", type=Path, default=RESULTS_DIR / "performance_metrics.json")
    args = parser.parse_args()

    res = run_performance_evaluation()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps({
        "cold_start": res["stage_profiling"]["cold_start"],
        "warm_qa_p95_ms": res["stage_profiling"]["warm_steady_state_n25"]["end_to_end_qa"]["p95_ms"],
        "scale_2500_ret_p95_ms": res["scalability_tiers"][-1]["retrieval_pipeline_latency"]["p95_ms"],
        "concurrency_20_rps": res["concurrency_load_test"][-1]["requests_per_second"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
