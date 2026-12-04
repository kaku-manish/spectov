# Phase 7 — Performance, Scalability & Concurrent Load Report

**Source Data:** [performance_metrics.json](file:///d:/spectov/evaluation/results/performance_metrics.json)  
**Hardware / OS:** Windows 10 (`10.0.26300`), `18` CPU cores, `15.5 GB` physical RAM, Python `3.11.9`  
**Execution Stack:** Isolated `InMemoryGraphState` + Temp `ChromaDatabase` (`cpu` `all-MiniLM-L6-v2` `384`-d embeddings)

---

## 1. Cold-Start vs Warm Steady-State Stage Profiling

### Cold-Start Overhead
- **Embedding Model Load (`sentence-transformers/all-MiniLM-L6-v2`):** `247.96 ms`
- **First Vector Query (ChromaDB + Encode):** `22.09 ms`
- **First E2E Retrieval QA:** `24.53 ms`

### Warm Steady-State Latency Breakdown (`N=25` Iterations After Warmup)

| Pipeline Stage | Min (ms) | Mean (ms) | Median (ms) | P95 (ms) | Max (ms) |
|---|---:|---:|---:|---:|---:|
| **Extraction (Mocked JSON Parse + Normalization)** | `0.57` | `0.642` | `0.61` | `0.78` | `0.95` |
| **Entity Resolution** | `2.78` | `3.274` | `3.28` | `3.68` | `3.76` |
| **Single Text Embedding (`CPU`)** | `10.30` | `13.131` | `13.21` | `15.23` | `15.43` |
| **ChromaDB Cosine Search** | `3.91` | `4.562` | `4.56` | `5.11` | `5.16` |
| **Graph Traversal** | `6.68` | `7.672` | `7.62` | `8.45` | `8.63` |
| **Phase 4 Contradiction & Decision Engine** | `151.45` | `177.986` | `175.86` | `206.75` | `207.96` |
| **Transactional Apply (Graph + Chroma Sync)** | `85.61` | `97.452` | `100.13` | `105.59` | `111.80` |
| **End-to-End Ingestion (Mocked Extraction -> Commit)** | `241.85` | `276.080` | `272.55` | `302.16` | `310.89` |
| **Phase 5 Retrieval Pipeline** | `25.25` | `36.461` | `36.51` | `41.02` | `52.99` |
| **Answer Synthesis (Deterministic)** | `0.12` | `0.166` | `0.17` | `0.18` | `0.19` |
| **End-to-End QA (Retrieval + Deterministic Synthesis)** | `25.37` | `36.626` | `36.70` | **`41.19`** | `53.15` |

> Live Gemini calls add network LLM generation latency (~`2.67s` mean extraction / `4.64s` mean QA observed in live samples).

---

## 2. Corpus Scalability Benchmark (`100` to `2,500` Records)

| Corpus Size | Single-Record Ingest Rate (rec/s) | Batch Vector Index Rate (rec/s) | Semantic Search P95 (ms) | Graph Entity Query P95 (ms) | Full Retrieval P95 (ms) |
|---:|---:|---:|---:|---:|---:|
| **`100`** | `22.80` | `250.61` | `18.16` | `2.13` | `23.38` |
| **`500`** | `22.99` | `357.61` | `20.91` | `8.73` | `37.72` |
| **`1,000`** | `24.09` | `345.41` | `17.08` | `16.99` | `63.70` |
| **`2,500`** | `24.16` | `343.24` | `22.88` | `38.80` | **`114.78`** |

> Process RSS reporting via Windows `psapi` returned `null` under Python `ctypes`; meanwhile HNSW semantic search stayed essentially constant (`18.16 ms -> 22.88 ms` P95) and linear in-memory entity lookup + retrieval stayed well inside interactive limits (`114.78 ms` P95 at `2,500` memories).

---

## 3. Concurrent HTTP Load Test (`1`, `5`, `10`, `20` Simulated Users)

Traffic mix (`40` requests per concurrency tier) executed against seeded FastAPI ASGI `TestClient`: `GET /api/memory/all`, `GET /api/graph`, `POST /api/search/semantic`, `POST /api/reasoning/evaluate`, `POST /api/query`.

| Concurrent Workers | Throughput (RPS) | Error Rate | Mean Latency (ms) | P95 Latency (ms) | `/api/memory/all` Mean (ms) | `/api/query` Mean (ms) | `/api/search/semantic` Mean (ms) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| **`1`** | `15.31` | **`0.0%`** (`0/40`) | `65.22` | `210.34` | `10.02` | `38.78` | `212.94` |
| **`5`** | `15.57` | **`0.0%`** (`0/40`) | `296.30` | `847.11` | `20.71` | `339.98` | `758.20` |
| **`10`** | `15.60` | **`0.0%`** (`0/40`) | `509.28` | `1,409.95` | `46.23` | `605.48` | `1,273.46` |
| **`20`** | `8.90` | **`0.0%`** (`0/40`) | `1,146.69` | `3,237.21` | `253.18` | `1,150.41` | `2,937.29` |

- **Zero HTTP failures (`0 / 160` requests across all tiers).**
- **Observed Bottleneck:** CPU-bound PyTorch `all-MiniLM-L6-v2` inference thread contention (`_lock` in `EmbeddingService`) queues concurrent `/api/search/semantic` and `/api/query` embedding generation above 10 parallel threads. Recommended future scaling: batched async embedding worker queue or ONNX/GPU inference.
