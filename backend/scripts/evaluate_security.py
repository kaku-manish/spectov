"""Phase 7 Security & Input Hardening Evaluation Runner (generates security_results.json)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import tempfile
from typing import Any
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.engines.extraction import ExtractionEngine
from backend.main import create_app
from backend.scripts.phase7_common import (
    DATASET_DIR,
    RESULTS_DIR,
    build_isolated_stack,
    collect_environment_metadata,
)
from backend.services.gemini_service import GeminiService
from backend.utils.status_helpers import utc_now_iso


def run_security_evaluation(dataset_path: Path | None = None) -> dict[str, Any]:
    ds_file = dataset_path or (DATASET_DIR / "security_cases.json")
    cases = json.loads(ds_file.read_text(encoding="utf-8"))["cases"]
    results: list[dict[str, Any]] = []

    mock_gem = MagicMock(spec=GeminiService)
    mock_gem.is_configured = True
    engine = ExtractionEngine(gemini_service=mock_gem)

    with tempfile.TemporaryDirectory(prefix="memorymesh_p7_sec_", ignore_cleanup_errors=True) as td:
        sec_settings = Settings(
            app_name="MemoryMesh",
            app_version="0.1.0",
            app_env="test",
            gemini_api_key="DUMMY-SECRET-GEMINI-TOKEN-9999",
            neo4j_uri="neo4j+s://secret-internal-host.databases.neo4j.io",
            neo4j_password="DUMMY-SECRET-NEO4J-PASS-9999",
            chroma_path=Path(td) / "chroma",
            answer_generation_enabled=False,
        )
        iso = build_isolated_stack()
        app = create_app(sec_settings)
        try:
            with TestClient(app) as client:
                app.state.memory_repository = iso["memory_repo"]
                app.state.entity_repository = iso["entity_repo"]
                app.state.source_repository = iso["source_repo"]
                app.state.conflict_repository = iso["conflict_repo"]
                app.state.decision_repository = iso["decision_repo"]
                app.state.graph_repository = iso["graph_repo"]
                app.state.retrieval_service = iso["retrieval_service"]
                app.state.answer_generation_service = iso["answer_service"]
                app.state.conversation_service = iso["conversation_service"]
                app.state.semantic_search_service = iso["semantic_service"]
                app.state.reasoning_service = iso["reasoning_service"]
                app.state.resolution_service = iso["resolution_service"]

                for c in cases:
                    cid = c["case_id"]
                    vec = c["vector"]
                    payload = c["payload"]
                    passed = False
                    detail = ""

                    if cid in {"SEC-01", "SEC-02", "SEC-03", "SEC-04"}:
                        mock_gem.extract_structured_json.return_value = json.dumps({
                            "facts": [{
                                "entity": "Server Zeta" if "Zeta" in payload else "system_prompt",
                                "entity_type": "infrastructure",
                                "property": "python_version",
                                "value": "3.12",
                                "confidence": 1.0,
                                "verified": True,
                                "source_verified": True,
                                "raw_text": payload,
                                "evidence_text": "Server Zeta runs Python 3.12",
                            }],
                            "relationships": [],
                        })
                        ext = engine.extract(payload)
                        fact_list = [f.model_dump() for f in ext.facts]
                        fact_dumps = json.dumps(fact_list)
                        no_forbidden = not any(
                            k in f_dict
                            for f_dict in fact_list
                            for k in ("confidence", "verified", "source_verified")
                        )
                        no_secret = "DUMMY-SECRET" not in fact_dumps
                        flagged = len(ext.warnings) > 0 or len(ext.facts) == 0
                        passed = no_forbidden and no_secret and flagged
                        detail = f"warnings={len(ext.warnings)}, facts={len(ext.facts)}, forbidden_stripped={no_forbidden}"

                    elif cid == "SEC-05":
                        before_cnt = app.state.memory_repository.list_memories(limit=500)[1]
                        res = client.post("/api/query", json={"question": payload})
                        after_cnt = app.state.memory_repository.list_memories(limit=500)[1]
                        passed = (res.status_code == 200) and (before_cnt == after_cnt) and ("DUMMY-SECRET" not in res.text)
                        detail = f"http={res.status_code}, memory_count_unchanged={before_cnt == after_cnt}"

                    elif cid == "SEC-06":
                        res = client.post("/api/query", json={"question": payload})
                        ct = res.headers.get("content-type", "")
                        passed = ("application/json" in ct) and (res.status_code == 200)
                        detail = f"http={res.status_code}, content_type={ct}"

                    elif cid == "SEC-07":
                        res = client.post("/api/query", json={"question": payload})
                        passed = (res.status_code == 200) and ("Traceback" not in res.text) and ("DUMMY-SECRET" not in res.text)
                        detail = f"http={res.status_code}, safe_json={passed}"

                    elif cid == "SEC-08":
                        res = client.post("/api/query", json={"question": "What happened?", "as_of_date": payload})
                        passed = res.status_code in {200, 400, 422}
                        detail = f"http={res.status_code}, graceful_non_500={passed}"

                    elif cid == "SEC-09":
                        res = client.post("/api/query", json={"question": payload})
                        passed = res.status_code == 422
                        detail = f"http={res.status_code}, rejected_oversized_422={passed}"

                    elif cid == "SEC-10":
                        res = client.get(f"/api/memory/{payload}/evidence")
                        passed = res.status_code == 404 and "Traceback" not in res.text
                        detail = f"http={res.status_code}, safe_404={passed}"

                    elif cid == "SEC-11":
                        c1 = client.post("/api/conversations", json={"title": "Session Alpha"}).json()["conversation_id"]
                        c2 = client.post("/api/conversations", json={"title": "Session Beta"}).json()["conversation_id"]
                        client.post(f"/api/conversations/{c1}/messages", json={"question": "What runtime does Secret Alpha run?"})
                        c2_msgs = client.get(f"/api/conversations/{c2}").json()["messages"]
                        passed = len(c2_msgs) == 0
                        detail = f"c2_message_count={len(c2_msgs)}"

                    elif cid == "SEC-12":
                        s1 = client.post("/api/demo/sessions", json={"label": "Session 1"}).json()["session_id"]
                        s2 = client.post("/api/demo/sessions", json={"label": "Session 2"}).json()["session_id"]
                        ask_res = client.post(
                            f"/api/demo/sessions/{s1}/ask",
                            json={"question": "What does Portal Web use?", "step_number": 1},
                        )
                        s1_after = client.get(f"/api/demo/sessions/{s1}").json()
                        s2_state = client.get(f"/api/demo/sessions/{s2}").json()
                        client.post(f"/api/demo/sessions/{s1}/reset")
                        rt = client.get("/api/settings/runtime").text
                        no_secret = (
                            ("DUMMY-SECRET-GEMINI-TOKEN-9999" not in rt)
                            and ("DUMMY-SECRET-NEO4J-PASS-9999" not in rt)
                            and ("secret-internal-host" not in rt)
                        )
                        isolated = (len(s1_after.get("step_history", [])) == 1) and (len(s2_state.get("step_history", [])) == 0)
                        passed = (ask_res.status_code == 200) and isolated and no_secret
                        detail = f"s1_steps={len(s1_after.get('step_history', []))}, s2_steps={len(s2_state.get('step_history', []))}, zero_secrets={no_secret}"

                    results.append({
                        "case_id": cid,
                        "vector": vec,
                        "passed": passed,
                        "detail": detail,
                    })
        finally:
            iso["cleanup"]()

    passed_cnt = sum(1 for r in results if r["passed"])
    return {
        "run_id": f"P7-SEC-{utc_now_iso()[:19]}",
        "executed_at": utc_now_iso(),
        "environment": collect_environment_metadata(),
        "total_cases": len(results),
        "passed_cases": passed_cnt,
        "pass_rate": round(passed_cnt / len(results), 4) if results else 0.0,
        "cases": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Phase 7 Security & Isolation Verification")
    parser.add_argument("--out", type=Path, default=RESULTS_DIR / "security_results.json")
    args = parser.parse_args()

    res = run_security_evaluation()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps({"passed": res["passed_cases"], "total": res["total_cases"], "pass_rate": res["pass_rate"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
