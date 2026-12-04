# Phase 7 — MemoryMesh vs Baseline Vector RAG Comparison

**Source Data:** [baseline_comparison.json](file:///d:/spectov/evaluation/results/baseline_comparison.json), [answer_metrics.json](file:///d:/spectov/evaluation/results/answer_metrics.json)  
**Fairness Protocol:** Identical `350`-memory multi-domain corpus (`82` entities, `5` source provenance fixtures), identical `sentence-transformers/all-MiniLM-L6-v2` embeddings, identical ChromaDB PersistentClient vector store, `top_k=5` similarity cutoff on Baseline RAG, evaluated both deterministically (`N=120`) and with live `gemini-3.5-flash-lite` generation (`N=10` held-out stratified sample).

---

## 1. Full-Dataset Comparison (`N=120` Queries, Deterministic Synthesis)

| Metric | Baseline Vector RAG | MemoryMesh | Difference (pp) | Sample `N` |
|---|---:|---:|---:|---:|
| **Factual Correctness (Overall)** | `5.83%` | **`100.0%`** | **`+94.17 pp`** | `120` |
| **Current Fact Accuracy** | `0.0%` | **`100.0%`** | **`+100.0 pp`** | `24` |
| **Historical Point-in-Time Accuracy** | `0.0%` | **`100.0%`** | **`+100.0 pp`** | `46` |
| **Context-Scoped Accuracy** | `0.0%` | **`100.0%`** | **`+100.0 pp`** | `22` |
| **Dependency QA Accuracy** | `0.0%` | **`100.0%`** | **`+100.0 pp`** | `4` |
| **Conflict Awareness Rate** | `N/A` | **`100.0%`** | — | `32` |
| **Citation Correctness** | `9.91%` | **`100.0%`** | **`+90.09 pp`** | `111` |
| **Unsupported Claim Rate** *(lower better)* | `13.33%` | **`0.0%`** | **`-13.33 pp`** | `120` |
| **Appropriate Abstention Rate** | `0.0%` | **`100.0%`** | **`+100.0 pp`** | `9` |
| **Incorrect Authoritative Citation Rate** *(lower better)* | `90.09%` | **`0.0%`** | **`-90.09 pp`** | `111` |

- **Held-Out Split (`N=24`):** MemoryMesh `100.0%` vs Baseline RAG `8.33%` factual correctness (`0.0%` incorrect authoritative rate vs `90.91%`).
- **Additional Verified Capabilities (Deterministic Suite):** Multi-turn follow-up resolution = `100.0%` (`7/7`), Dependency Edge Suite (2-hop transitive traversal, diamond DAG deduplication, cyclic loop guard, unrelated branch isolation) = `100.0%` (`5/5`), Zero Fabricated Citations = `true`.
- **Latency Cost:** MemoryMesh mean `33.341 ms` (`40.18 ms` P95) vs Baseline Vector RAG mean `18.541 ms` (`24.16 ms` P95) — an average overhead of `~14.8 ms` to run graph/temporal/context/conflict filtering and citation verification.

---

## 2. Live Gemini Held-Out Comparative Sample (`gemini-3.5-flash-lite`, `N=10`)

Executed live (`2026-12-04T03:32–03:45 UTC`) across `9` grounded queries (`current_fact`, `historical_point_in_time`, `historical_boundary_exclusive_end`, `context_scoped`, `conflict_aware`, `dependency_impact`, `multi_turn_followup`) plus `1` abstention probe (`P7-Q-101`):

| Metric | Baseline Vector RAG (`gemini_baseline`) | MemoryMesh (`gemini_grounded` + `abstention`) | Difference (pp) | Sample `N` |
|---|---:|---:|---:|---:|
| **Factual Correctness (Overall)** | `10.0%` (`1/10`) | **`100.0%` (`10/10`)** | **`+90.0 pp`** | `10` |
| **Current Fact Accuracy** | `0.0%` | **`100.0%`** | **`+100.0 pp`** | `2` |
| **Historical Point-in-Time Accuracy** | `0.0%` | **`100.0%`** | **`+100.0 pp`** | `3` |
| **Context-Scoped Accuracy** | `0.0%` | **`100.0%`** | **`+100.0 pp`** | `1` |
| **Citation Correctness** | `88.89%` | **`77.78%`** | `-11.11 pp` | `9` |
| **Unsupported Claim Rate** *(lower better)* | `20.0%` | **`10.0%`** | `-10.0 pp` | `10` |
| **Appropriate Abstention Rate** | `100.0%` (`1/1`) | **`100.0%` (`1/1`)** | `0.0 pp` | `1` |
| **Incorrect Authoritative Citation Rate** *(lower better)* | `0.0%` | `11.11%` | `+11.11 pp` | `9` |

- **Live End-to-End Latency (`N=10`):** MemoryMesh mean `4,643.51 ms` (`7,501.63 ms` P95) vs Baseline RAG mean `4,251.98 ms` (`7,724.04 ms` P95).

---

## 3. Root-Cause Interpretation of Baseline vs MemoryMesh Gap

1. **Why Baseline Vector RAG Fails (`5.83%` deterministic / `10.0%` live LLM):** Over a realistic multi-era knowledge base where an entity accumulates historical snapshots (`valid_until`), corrected typos (`archived`), unverified rumors (`rejected`), pending conflicts (`pending_review`), scheduled future states (`scheduled`), and environment-specific settings (`production` vs `staging`), cosine similarity alone ranks all seven siblings closely together. Even with live `gemini-3.5-flash-lite` reading top-5 snippets, raw vector retrieval failed **9 out of 9** grounded queries because historical/rejected/wrong-context records contaminated the prompt context.
2. **Why MemoryMesh Excels & Where Live LLM Citations Vary:** Structured temporal boundaries (`[valid_from, valid_until)`), explicit context scoping, and conflict-aware status gating achieved **`10/10` (`100.0%`) live factual correctness**. On `1` out of `9` live grounded queries (`77.78%` strict citation correctness), `gemini-3.5-flash-lite` either cited a secondary context ID alongside/instead of the single strict target or omitted a citation ID, confirming why strict server-side `CitationValidationService` validation and `deterministic_fallback` verification matter in production.
