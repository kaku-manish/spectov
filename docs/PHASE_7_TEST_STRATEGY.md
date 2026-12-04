# Phase 7 — Test Strategy & Verification Architecture

**Project:** MemoryMesh — Conflict-Aware Long-Term AI Memory (`SNH-AI-03`)  
**Phase:** Phase 7 — Comprehensive Testing, Benchmarking, Reliability Validation and Performance Evaluation  

---

## 1. Objectives & Verification Principles

Phase 7 establishes empirical engineering proof across six complementary quality dimensions without modifying production thresholds on held-out test splits or fabricating metrics:

1. **No Synthetic Gaming / Split Isolation:** Frozen benchmark datasets are split `60%` `dev` / `20%` `validation` / `20%` `held_out` by distinct entity families (`family_id` & entity sets verified disjoint in `test_phase7_heldout.py`).
2. **State-First Integrity Verification:** Decision correctness is validated **both** by 8-class action classification (`ADD`, `UPDATE`, `MERGE`, `COEXIST`, `REPLACE`, `REJECT`, `DISPUTE`, `FLAG`) **and** post-apply database/vector state assertions (`current`, `historical`, `archived`, `rejected`, `scheduled`, `pending_review`, `SUPERSEDES` edges, open conflicts, ChromaDB exclusion, audit log persistence).
3. **Fair Side-by-Side Comparison:** Conventional Vector RAG (`BaselineVectorRAG`) shares the exact same `all-MiniLM-L6-v2` CPU embedding model, ChromaDB vector index (`350` multi-domain records), `top_k=5` similarity cutoff, and `gemini-3.5-flash-lite` generation backend when live mode is active.
4. **Honest Infrastructure Boundaries:** Cloud AuraDB (`a8592f19.databases.neo4j.io:7687`) failed DNS resolution (`NXDOMAIN`) during pre-evaluation checks; therefore database-backed engine benchmarks ran in isolated `InMemoryGraphState` + persistent temp `ChromaDatabase` stores alongside bounded live Gemini API samples and live Neo4j connectivity diagnostics.

---

## 2. Test Pyramid & Automation Matrix

| Layer | Suite / Script | Scope & Count | Purpose |
|---|---|---|---|
| **Unit & Engine Suites** | `backend/tests/test_*.py` | Phases 1–6 regression | Schema validation, normalization, reasoning rules, ranking, retrieval, API contracts |
| **Integration — Integrity & Concurrency** | `backend/tests/integration/test_phase7_integrity_and_sync.py` | Graph & vector lifecycle | `ADD/MERGE/REJECT/UPDATE/REPLACE` sync, Chroma write failure backfill recovery, double-confirmation lock, mid-apply rollback safety |
| **Integration — Failure Recovery** | `backend/tests/integration/test_phase7_failure_recovery.py` | Fault injection | Gemini `429`/`503`/timeout/malformed JSON fallback, invalid embedder handling, ChromaDB persistence across restarts, offline Neo4j health safety |
| **Integration — Evaluation API** | `backend/tests/integration/test_phase7_evaluation_api.py` | API & export contract | Stored summary loading, JSON/CSV/Markdown exports (`Content-Disposition`, zero secret leak) |
| **Security & Isolation** | `backend/tests/security/test_phase7_security.py` + `evaluate_security.py` | `12` attack vectors (`SEC-01`..`SEC-12`) | Prompt injection delimiter breakout, key stripping, read-only QA invariant, XSS JSON safety, Cypher traversal, oversized rejection (`422`), session isolation, credential redaction |
| **Held-Out Regression Gates** | `backend/tests/regression/test_phase7_heldout.py` | Disjoint split + quality gates | Verifies zero `dev`/`validation`/`held_out` leakage, `0` unsafe replaces, zero fabricated citations, and held-out F1/accuracy floors |
| **Benchmark Harness** | `backend/scripts/run_phase7_evaluation.py` | `220` ingestion + `120` QA + load/scale | Generates `evaluation/results/*.json` & `*.csv` artifacts reproducibly |
| **Frontend Browser E2E** | `frontend/tests/e2e/phase7_e2e.mjs` + `run_phase7_e2e.py` | All `12` routes, `5` viewports | Full 8-step + custom Demo Lab flow, Evaluation slice filters, Forest Green/Gray/Terracotta chart check, exports, responsive overflow `<=4px` |

---

## 3. Execution Commands

```powershell
# 1. Pre-evaluation live dependency diagnostics
.\backend\.venv\Scripts\python.exe -m backend.tests.verify_live_connections

# 2. Complete Phase 7 master evaluation (deterministic + bounded live Gemini samples)
.\backend\.venv\Scripts\python.exe -m backend.scripts.run_phase7_evaluation --live-gemini

# 3. Full Phase 1-7 backend pytest suite
.\backend\.venv\Scripts\pytest.exe -c backend\pytest.ini backend\tests -v

# 4. Frontend production bundle & Playwright E2E
npm.cmd --prefix frontend run build
.\backend\.venv\Scripts\python.exe frontend\run_phase7_e2e.py
```
