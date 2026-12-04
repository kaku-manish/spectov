# MemoryMesh — Phase 5 Evaluation & Benchmark Report

**Project:** MemoryMesh — Conflict-Aware Long-Term AI Memory (`SNH-AI-03`)  
**Date:** `2026-12-03`  
**Benchmark Script:** [`backend/scripts/evaluate_phase5.py`](file:///d:/spectov/backend/scripts/evaluate_phase5.py)

---

## 1. Evaluation Setup & Isolation Scope

- **Isolated Evaluation Namespace:** `evaluate_phase5.py` constructs a standalone temporary `ChromaDatabase` + `InMemoryGraphState` harness seeded with **14 structured memory records** across `Server Demo`, `Server Alpha`, `Server Legacy`, `Postgres Primary`, `API Service`, `Billing Portal`, `Redis Cluster`, and `Alice Chen` (covering current facts, `3.10 -> 3.12` historical supersession, `2.7-typo` replaced error, future `3.14` scheduled upgrade, multi-environment & multi-domain scoping, open conflict + rejected rumor, 2-hop dependencies, unknown temporal bounds, and unstored entities).
- **Telemetry Separation:** Evaluation runs do not touch persistent Neo4j/ChromaDB storage and do not increment operational dashboard `query_metrics`.
- **Two Systems Compared Over All 16 Evaluation Queries (`E01`–`E16`):**
  1. **MemoryMesh Phase 5 (`POST /api/query` full pipeline):** Intent classification, entity/property/context/temporal parsing, dual graph+vector hybrid retrieval, property/conflict/context/temporal filtering, 6-factor evidence ranking, and citation-verified answer synthesis.
  2. **Evaluation-Only Baseline Vector RAG:** `Query -> all-MiniLM-L6-v2 -> ChromaDB top-k (k=3) -> naive synthesis` without graph filtering, temporal validity checks, context isolation, conflict disclosure, or abstention guards.

---

## 2. Side-by-Side Controlled Benchmark Results (`evaluate_phase5.py --json`)

Verified output (`live_gemini: false`, deterministic synthesis):

| Metric | MemoryMesh Phase 5 | Baseline Vector RAG | Delta |
| --- | --- | --- | --- |
| **Total Evaluation Cases** | `16` | `16` | — |
| **Recall@K** | **`1.000`** | `0.893` | `+0.107` |
| **Precision@K** | **`0.867`** | `0.333` | `+0.534` |
| **Mean Reciprocal Rank (MRR)** | **`0.952`** | `0.845` | `+0.107` |
| **Current Fact Accuracy** (`E01`–`E03`) | **`1.000`** (`3/3`) | `0.333` (`1/3`) | `+0.667` |
| **Historical Accuracy** (`E04`–`E06`) | **`1.000`** (`3/3`) | `0.333` (`1/3`) | `+0.667` |
| **Context-Specific Accuracy** (`E07`–`E09`) | **`1.000`** (`3/3`) | `0.000` (`0/3`) | `+1.000` |
| **Conflict-Aware Accuracy** (`E10`–`E12`) | **`1.000`** (`3/3`) | `0.000` (`0/3`) | `+1.000` |
| **Overall Factual Correctness** (`E01`–`E16`) | **`1.000`** (`16/16`) | `0.125` (`2/16`) | `+0.875` |
| **Citation Correctness** | **`1.000`** | `1.000` | `0.000` |
| **Citation Coverage** | **`1.000`** | `1.000` | `0.000` |
| **Unsupported Claim Rate** | **`0.000`** (`0/16`) | `0.625` (`10/16`) | `-0.625` |
| **Appropriate Abstention Rate** (`E15`–`E16`) | **`1.000`** (`2/2`) | `0.000` (`0/2`) | `+1.000` |
| **Incorrect Authoritative Rate** | **`0.000`** (`0/16`) | `0.625` (`10/16`) | `-0.625` |
| **Avg Retrieval Latency** | `28.93 ms` | `21.21 ms` | `+7.72 ms` |
| **P95 Retrieval Latency** | `80.06 ms` | `31.96 ms` | `+48.10 ms` |
| **Avg End-to-End Latency** | `29.43 ms` | `21.42 ms` | `+8.01 ms` |

### Key Failure Modes Eliminated vs. Baseline Vector RAG
- **Context Mixing (`E07`–`E09`):** Naive Vector RAG returned both `development (3.11)` and `production (3.12)` or `Python` and `Kotlin` together (`0.000` accuracy); MemoryMesh isolated the exact context (`1.000`).
- **Temporal Confusion & Corrected False Claims (`E04`, `E06`, `E16`):** Baseline RAG surfaced current `3.12` on `2024-06-01`, mixed scheduled/unknown claims into `Server Demo`, and guessed `3.10`/`3.11` for `January 2020`. MemoryMesh reconstructed `3.10` on `2024-06-01`, excluded the replaced `2.7-typo` claim, and safely abstained on `2020-01-15`.
- **Conflict Blindness (`E10`–`E12`):** Baseline RAG pulled `MySQL 5.7` (`status=rejected`) into top-3 chunks for `Server Alpha`; MemoryMesh suppressed `rejected` claims from factual answers, surfaced open conflict notes accurately, and explained `DEC-EVAL-REJECT` only when explicitly audited.
- **Unstored Entity Hallucination (`E15`):** For `"What operating system does Server Q use?"`, Baseline RAG returned top-3 unrelated `Server Demo` / `Server Alpha` chunks (`62.5%` incorrect authoritative rate overall), whereas MemoryMesh safely abstained (`0.0%`).

---

## 3. Live Gemini Grounded QA Verification

Tested directly against live Google Gemini (`gemini-3.5-flash-lite`) over the isolated evaluation harness:

- **Query 1:** `"What Python version does Server Demo use in production?"`
  - **`answer_mode`:** `gemini_grounded`
  - **Response:** `"Server Demo currently uses Python 3.12 in production [MEM-4C4E254B4C5B]. Additionally, an upgrade to Python 3.14 is scheduled for 2030 [MEM-6566DD8D8B3F]."`
  - **Citations & Validation:** `["MEM-4C4E254B4C5B", "MEM-6566DD8D8B3F"]`, `citation_validation.valid = true`.
- **Query 2:** `"What Python version did Server Demo run on June 1, 2024?"` (`as_of_date="2024-06-01"`)
  - **`answer_mode`:** `gemini_grounded`
  - **Response:** `"On June 1, 2024, Server Demo ran Python version 3.10 in production [MEM-2BE1B1DE45C0]."`
  - **Citations & Validation:** `["MEM-2BE1B1DE45C0"]`, `citation_validation.valid = true`.

---

## 4. Regression & Phase 5 Pytest Results

Command run after final edits: `.\backend\.venv\Scripts\python.exe -m pytest backend\tests -v --tb=short`

- **Result:** **`108 passed, 0 failed, 0 skipped`** in `37.45s`
  - **92/92** preserved Phase 1–4 regression tests passed.
  - **16/16** Phase 5 tests passed across 7 dedicated test suites (`test_query_understanding.py`, `test_hybrid_retrieval.py`, `test_temporal_retrieval.py`, `test_context_retrieval.py`, `test_conflict_retrieval.py`, `test_answer_generation.py`, `test_conversations.py`).
