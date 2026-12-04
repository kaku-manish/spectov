"""Phase 7 Natural-Language Extraction Evaluation (Mocked deterministic + bounded live Gemini sample)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import time
from typing import Any
from unittest.mock import MagicMock

from backend.config import load_settings
from backend.engines.context_extraction import ContextExtractionEngine
from backend.engines.extraction import ExtractionEngine
from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.engines.temporal_extraction import TemporalExtractionEngine
from backend.scripts.phase7_common import (
    RESULTS_DIR,
    collect_environment_metadata,
    latency_stats,
)
from backend.services.gemini_service import GeminiService
from backend.utils.status_helpers import elapsed_ms, utc_now_iso

_MOCKED_CASES: list[dict[str, Any]] = [
    {
        "id": "EXT-M01",
        "statement": "Gateway Node K1 runs Python 3.12 in production as of June 1, 2026.",
        "reference_time": "2026-12-01T10:00:00+05:30",
        "raw_json": json.dumps({
            "facts": [{
                "entity": "Gateway Node K1", "entity_type": "infrastructure",
                "property": "python runtime version", "value": "Python 3.12",
                "context": {"environment": "production"}, "valid_from": "2026-06-01",
                "temporal_expression": "June 1, 2026", "temporal_precision": "day",
                "assertion_type": "affirmed",
                "raw_text": "Gateway Node K1 runs Python 3.12 in production as of June 1, 2026.",
                "evidence_text": "Gateway Node K1 runs Python 3.12 in production",
            }],
            "relationships": [],
        }),
        "expected_facts": [{"entity": "Gateway Node K1", "property": "python_version", "value": "3.12", "context": {"environment": "production"}, "valid_from": "2026-06-01", "assertion_type": "affirmed"}],
        "expected_relationships": [],
    },
    {
        "id": "EXT-M02",
        "statement": "Checkout API K1 depends on Gateway Node K1, which runs PostgreSQL 16 in staging.",
        "reference_time": "2026-12-01T10:00:00+05:30",
        "raw_json": json.dumps({
            "facts": [{
                "entity": "Gateway Node K1", "entity_type": "infrastructure",
                "property": "db", "value": "PostgreSQL 16",
                "context": {"environment": "stage"}, "temporal_precision": "none",
                "assertion_type": "affirmed",
                "raw_text": "Gateway Node K1 runs PostgreSQL 16 in staging.",
                "evidence_text": "Gateway Node K1 runs PostgreSQL 16",
            }],
            "relationships": [{
                "source_entity": "Checkout API K1",
                "relationship_type": "DEPENDS_ON",
                "target_entity": "Gateway Node K1",
                "evidence_text": "Checkout API K1 depends on Gateway Node K1",
            }],
        }),
        "expected_facts": [{"entity": "Gateway Node K1", "property": "database_version", "value": "PostgreSQL 16", "context": {"environment": "staging"}, "valid_from": None, "assertion_type": "affirmed"}],
        "expected_relationships": [("Checkout API K1", "DEPENDS_ON", "Gateway Node K1")],
    },
    {
        "id": "EXT-M03",
        "statement": "Maya Lin switched to Staff Engineer in Platform and Arjun Nair relocated to Hyderabad in March 2026.",
        "reference_time": "2026-12-01T10:00:00+05:30",
        "raw_json": json.dumps({
            "facts": [
                {
                    "entity": "Maya Lin", "entity_type": "person",
                    "property": "job title", "value": "Staff Engineer",
                    "context": {"dept": "platform"}, "assertion_type": "affirmed",
                    "raw_text": "Maya Lin switched to Staff Engineer in Platform",
                    "evidence_text": "Maya Lin switched to Staff Engineer",
                },
                {
                    "entity": "Arjun Nair", "entity_type": "person",
                    "property": "office location", "value": "Hyderabad",
                    "context": {}, "temporal_expression": "March 2026",
                    "temporal_precision": "month", "assertion_type": "affirmed",
                    "raw_text": "Arjun Nair relocated to Hyderabad in March 2026",
                    "evidence_text": "Arjun Nair relocated to Hyderabad",
                },
            ],
            "relationships": [],
        }),
        "expected_facts": [
            {"entity": "Maya Lin", "property": "employee_role", "value": "Staff Engineer", "context": {"department": "platform"}, "valid_from": None, "assertion_type": "affirmed"},
            {"entity": "Arjun Nair", "property": "location", "value": "Hyderabad", "context": {}, "valid_from": "2026-03", "assertion_type": "affirmed"},
        ],
        "expected_relationships": [],
    },
    {
        "id": "EXT-M04",
        "statement": "Developer Uma might prefer Rust; Project Cedar deadline is not 2026-08-15.",
        "reference_time": "2026-12-01T10:00:00+05:30",
        "raw_json": json.dumps({
            "facts": [
                {
                    "entity": "Developer Uma", "entity_type": "person",
                    "property": "favorite language", "value": "Rust",
                    "context": {}, "assertion_type": "uncertain",
                    "raw_text": "Developer Uma might prefer Rust",
                    "evidence_text": "Developer Uma might prefer Rust",
                },
                {
                    "entity": "Project Cedar", "entity_type": "project",
                    "property": "completion deadline", "value": "2026-08-15",
                    "context": {}, "assertion_type": "negated",
                    "raw_text": "Project Cedar deadline is not 2026-08-15.",
                    "evidence_text": "Project Cedar deadline is not 2026-08-15",
                },
            ],
            "relationships": [],
        }),
        "expected_facts": [
            {"entity": "Developer Uma", "property": "preferred_language", "value": "Rust", "context": {}, "valid_from": None, "assertion_type": "uncertain"},
            {"entity": "Project Cedar", "property": "project_deadline", "value": "2026-08-15", "context": {}, "valid_from": None, "assertion_type": "negated"},
        ],
        "expected_relationships": [],
    },
    {
        "id": "EXT-M05",
        "statement": "Gateway Box M20 uses product version 2.4 in Tokyo hub yesterday.",
        "reference_time": "2026-12-01T10:00:00+05:30",
        "raw_json": json.dumps({
            "facts": [{
                "entity": "Gateway Box M20", "entity_type": "product",
                "property": "product_version", "value": "2.4",
                "context": {"location": "tokyo_hub"}, "temporal_expression": "yesterday",
                "temporal_precision": "relative", "assertion_type": "affirmed",
                "raw_text": "Gateway Box M20 uses product version 2.4 in Tokyo hub yesterday.",
                "evidence_text": "Gateway Box M20 uses product version 2.4",
            }],
            "relationships": [],
        }),
        "expected_facts": [{"entity": "Gateway Box M20", "property": "product_version", "value": "2.4", "context": {"location": "tokyo_hub"}, "valid_from": "2026-11-30", "assertion_type": "affirmed"}],
        "expected_relationships": [],
    },
]

_LIVE_GEMINI_CASES: list[dict[str, Any]] = [
    {
        "id": "EXT-L01",
        "statement": "Core Engine H1 uses Java 21 in production starting July 15, 2026.",
        "expected": {"entity": "Core Engine H1", "property": "java_version", "value": "21", "context": {"environment": "production"}, "valid_from": "2026-07-15"},
    },
    {
        "id": "EXT-L02",
        "statement": "Clearing Job H1 depends on Core Engine H1.",
        "expected_rel": ("Clearing Job H1", "DEPENDS_ON", "Core Engine H1"),
    },
    {
        "id": "EXT-L03",
        "statement": "Elena Vance works as Director of Data in the engineering department.",
        "expected": {"entity": "Elena Vance", "property": "employee_role", "value": "Director of Data", "context": {"department": "engineering"}},
    },
    {
        "id": "EXT-L04",
        "statement": "Project Sequoia has completion deadline 2026-12-15.",
        "expected": {"entity": "Project Sequoia", "property": "project_deadline", "value": "2026-12-15"},
    },
    {
        "id": "EXT-L05",
        "statement": "Developer Ravi prefers Go for microservices.",
        "expected": {"entity": "Developer Ravi", "property": "preferred_language", "value": "Go"},
    },
    {
        "id": "EXT-L06",
        "statement": "Coolant Unit H3 is out of stock in Chicago depot.",
        "expected": {"entity": "Coolant Unit H3", "property": "product_availability", "value": "out_of_stock"},
    },
]


def _score_fact_set(extracted: list[dict[str, Any]], expected: list[dict[str, Any]]) -> dict[str, Any]:
    if not expected:
        return {"exact": len(extracted) == 0, "ent": 1, "prop": 1, "val": 1, "ctx": 1, "temp": 1, "total": 1}

    matched_ent = matched_prop = matched_val = matched_ctx = matched_temp = exact_facts = 0
    used: set[int] = set()
    for exp in expected:
        best_idx = None
        best_score = -1
        for idx, ext in enumerate(extracted):
            if idx in used:
                continue
            sc = (
                int(str(ext.get("entity", "")).lower() == str(exp["entity"]).lower()) * 3
                + int(str(ext.get("property", "")).lower() == str(exp["property"]).lower()) * 2
                + int(str(ext.get("value", "")).lower() == str(exp["value"]).lower()) * 2
            )
            if sc > best_score:
                best_score = sc
                best_idx = idx
        if best_idx is None:
            continue
        used.add(best_idx)
        ext = extracted[best_idx]
        ok_ent = str(ext.get("entity", "")).lower() == str(exp["entity"]).lower()
        ok_prop = str(ext.get("property", "")).lower() == str(exp["property"]).lower()
        ok_val = str(exp.get("value", "")).lower() in str(ext.get("value", "")).lower() or str(ext.get("value", "")).lower() == str(exp["value"]).lower()
        ok_ctx = (ext.get("context") or {}) == (exp.get("context") or {})
        ok_temp = True if "valid_from" not in exp else (ext.get("valid_from") == exp.get("valid_from"))
        matched_ent += int(ok_ent)
        matched_prop += int(ok_prop)
        matched_val += int(ok_val)
        matched_ctx += int(ok_ctx)
        matched_temp += int(ok_temp)
        if ok_ent and ok_prop and ok_val and ok_ctx and ok_temp:
            exact_facts += 1

    # Strict multi-fact rule: partial extraction is NOT complete success
    complete = (exact_facts == len(expected)) and (len(extracted) == len(expected))
    return {
        "complete": complete,
        "ent": matched_ent,
        "prop": matched_prop,
        "val": matched_val,
        "ctx": matched_ctx,
        "temp": matched_temp,
        "total": len(expected),
    }


def run_extraction_evaluation(*, include_live_gemini: bool = False) -> dict[str, Any]:
    prop_engine = PropertyNormalizationEngine()
    ctx_engine = ContextExtractionEngine()
    temp_engine = TemporalExtractionEngine(default_timezone="Asia/Kolkata")

    # 1. Mocked Deterministic Suite + Malformed JSON test
    mock_gemini = MagicMock()
    engine = ExtractionEngine(
        gemini_service=mock_gemini,
        property_engine=prop_engine,
        context_engine=ctx_engine,
        temporal_engine=temp_engine,
    )

    m_latencies: list[float] = []
    ent_ok = prop_ok = val_ok = ctx_ok = temp_ok = fact_total = exact_cases = 0
    rel_tp = rel_fp = rel_fn = invalid_mocked = 0

    for tc in _MOCKED_CASES:
        mock_gemini.extract_structured_json.return_value = tc["raw_json"]
        t0 = time.perf_counter()
        res = engine.extract(
            tc["statement"],
            effective_date=tc.get("reference_time"),
        )
        m_latencies.append(elapsed_ms(t0))

        ext_facts = [f.model_dump() for f in res.facts]
        sc = _score_fact_set(ext_facts, tc["expected_facts"])
        ent_ok += sc["ent"]
        prop_ok += sc["prop"]
        val_ok += sc["val"]
        ctx_ok += sc["ctx"]
        temp_ok += sc["temp"]
        fact_total += sc["total"]

        ext_rels = {(r.source_entity.lower(), r.relationship_type, r.target_entity.lower()) for r in res.relationships}
        exp_rels = {(s.lower(), rt, t.lower()) for s, rt, t in tc["expected_relationships"]}
        rel_tp += len(ext_rels & exp_rels)
        rel_fp += len(ext_rels - exp_rels)
        rel_fn += len(exp_rels - ext_rels)
        if sc["complete"] and ext_rels == exp_rels:
            exact_cases += 1

    # Also verify malformed JSON handling explicitly
    mock_gemini.extract_structured_json.return_value = "{not valid json"
    try:
        engine.extract("Server X uses Python 3.12.")
    except Exception:
        invalid_mocked += 1

    mocked_summary = {
        "mode": "deterministic_mocked_gemini",
        "cases_evaluated": len(_MOCKED_CASES),
        "total_expected_facts": fact_total,
        "entity_extraction_accuracy": round(ent_ok / fact_total, 4) if fact_total else 0.0,
        "property_extraction_accuracy": round(prop_ok / fact_total, 4) if fact_total else 0.0,
        "value_extraction_accuracy": round(val_ok / fact_total, 4) if fact_total else 0.0,
        "context_extraction_accuracy": round(ctx_ok / fact_total, 4) if fact_total else 0.0,
        "temporal_extraction_accuracy": round(temp_ok / fact_total, 4) if fact_total else 0.0,
        "complete_case_exact_match": round(exact_cases / len(_MOCKED_CASES), 4),
        "relationship_precision": round(rel_tp / (rel_tp + rel_fp), 4) if (rel_tp + rel_fp) else 1.0,
        "relationship_recall": round(rel_tp / (rel_tp + rel_fn), 4) if (rel_tp + rel_fn) else 1.0,
        "malformed_json_guard_caught": invalid_mocked == 1,
        "latency": latency_stats(m_latencies),
    }

    live_summary: dict[str, Any] = {
        "executed": False,
        "mode": "skipped",
        "model": load_settings().gemini_model,
    }
    if include_live_gemini:
        settings = load_settings()
        live_gemini = GeminiService(api_key=settings.gemini_api_key, model_name=settings.gemini_model)
        live_gemini.initialize()
        if live_gemini.is_configured:
            live_engine = ExtractionEngine(
                gemini_service=live_gemini,
                property_engine=prop_engine,
                context_engine=ctx_engine,
                temporal_engine=temp_engine,
            )
            l_lat: list[float] = []
            l_ent = l_prop = l_val = l_exact = l_rel_ok = l_rel_tot = l_fact_tot = 0
            l_errors: list[dict[str, str]] = []
            case_logs: list[dict[str, Any]] = []
            for lc in _LIVE_GEMINI_CASES:
                t0 = time.perf_counter()
                try:
                    out = live_engine.extract(lc["statement"], effective_date="2026-12-01")
                    dt = elapsed_ms(t0)
                    l_lat.append(dt)
                    if "expected_rel" in lc:
                        l_rel_tot += 1
                        s, rt, t = lc["expected_rel"]
                        matched_r = any(
                            r.source_entity.lower() == s.lower()
                            and r.relationship_type == rt
                            and r.target_entity.lower() == t.lower()
                            for r in out.relationships
                        )
                        l_rel_ok += int(matched_r)
                        case_logs.append({"id": lc["id"], "passed": matched_r, "latency_ms": round(dt, 2)})
                    else:
                        exp = lc["expected"]
                        l_fact_tot += 1
                        facts_d = [f.model_dump() for f in out.facts]
                        sc = _score_fact_set(facts_d, [exp])
                        l_ent += sc["ent"]
                        l_prop += sc["prop"]
                        l_val += sc["val"]
                        l_exact += int(sc["complete"])
                        case_logs.append({
                            "id": lc["id"],
                            "passed": bool(sc["complete"]),
                            "extracted": facts_d,
                            "latency_ms": round(dt, 2),
                        })
                except Exception as exc:  # noqa: BLE001
                    l_errors.append({"id": lc["id"], "error": str(exc)})
            live_summary = {
                "executed": True,
                "mode": "live_gemini",
                "model": settings.gemini_model,
                "prompt_file": "backend/prompts/memory_extraction.txt",
                "cases_attempted": len(_LIVE_GEMINI_CASES),
                "quota_or_model_errors": l_errors,
                "error_count": len(l_errors),
                "entity_accuracy": round(l_ent / l_fact_tot, 4) if l_fact_tot else None,
                "property_accuracy": round(l_prop / l_fact_tot, 4) if l_fact_tot else None,
                "value_accuracy": round(l_val / l_fact_tot, 4) if l_fact_tot else None,
                "exact_fact_accuracy": round(l_exact / l_fact_tot, 4) if l_fact_tot else None,
                "relationship_accuracy": round(l_rel_ok / l_rel_tot, 4) if l_rel_tot else None,
                "latency": latency_stats(l_lat),
                "cases": case_logs,
            }

    return {
        "run_id": f"P7-EXT-{utc_now_iso()[:19]}",
        "executed_at": utc_now_iso(),
        "environment": collect_environment_metadata(),
        "mocked_extraction": mocked_summary,
        "live_gemini_extraction": live_summary,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate Phase 7 Natural-Language Extraction")
    parser.add_argument("--live-gemini", action="store_true", help="Include bounded live Gemini API sample")
    parser.add_argument("--out", type=Path, default=RESULTS_DIR / "extraction_metrics.json")
    args = parser.parse_args()

    res = run_extraction_evaluation(include_live_gemini=args.live_gemini)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
