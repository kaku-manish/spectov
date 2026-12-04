# MemoryMesh (`SNH-AI-03`) — Hackathon Pitch Deck

---

## Slide 1 — Title: MemoryMesh
- **Headline:** Conflict-Aware Long-Term AI Memory
- **Problem Statement ID:** `SNH-AI-03`
- **Tagline:** Stop overwriting truth, start reasoning over evidence, time, and context.
- **Core Stack:** FastAPI + Neo4j Knowledge Graph + ChromaDB (`all-MiniLM-L6-v2`) + Gemini (`gemini-3.5-flash-lite`) + React 19.

---

## Slide 2 — The Problem With Vector-Only Agent Memory
- **Silent Amnesia & Hallucinated Citations:** Standard RAG retrieves chunks solely by cosine similarity (`9.17%` ablation accuracy on our temporal/conflict benchmark; `5.83%` end-to-end factual correctness vs. `100.0%` deterministic / `100.0%` live Gemini sample in MemoryMesh).
- **Three Real-World Failure Modes:**
  1. **Stale Facts:** Returning `Python 3.10` after a production migration to `3.12`.
  2. **Context Bleed:** Mixing `development` configuration into `production` incident answers.
  3. **Unverified Overwrites:** Letting a Slack rumor silently erase an authoritative CMDB record.

---

## Slide 3 — The MemoryMesh Architecture
- **Dual-Store Design:**
  - **Neo4j Graph (Authoritative State):** `Entity`, `Memory` `[valid_from, valid_until)`, `Context`, `Source`, `Conflict`, `MemoryEvent`, and `MemoryDecision` nodes connected via `HAS_MEMORY`, `SUPERSEDES`, `CONTRADICTS`, `SUPPORTS`, `DEPENDS_ON`.
  - **ChromaDB Index (Derived Lookup):** Re-hydrates active vectors against graph state (`29` active vectors for `30` sample records; `1` `archived` claim excluded).
- **Read-Only Grounded QA (`Ask MemoryMesh`):** Never mutates graph state during chat; validates every cited ID (`ALLOW_GENERAL_KNOWLEDGE_FALLBACK=false`) and safely abstains (`100.0%`) when evidence is missing.

---

## Slide 4 — Phase 4 Intelligent Decision Engine (`8` Operations)
- Every incoming claim passes through **7 specialized deterministic engines** (Context, Temporal, Duplicate, Contradiction, Provenance, Confidence, Dependency Impact) before human-gated application:
  - `ADD`: Clean new fact (`2026-01-01`).
  - `MERGE`: Independent source corroboration without duplicate active nodes.
  - `UPDATE`: Verified migration closes old fact (`status='historical'`, `valid_until`) and links `SUPERSEDES`.
  - `COEXIST`: Distinct explicit contexts (`production` vs. `development`).
  - `REPLACE`: Explicit confirmation (`confirm_replace=true`) + verified source required to archive false claims.
  - `REJECT`: Low-authority unverified source (`0.35`) blocked against verified CMDB (`0.95`).
  - `DISPUTE` vs. **`FLAG` (Conservative Safety)**: Concrete date overlap triggers `DISPUTE` (`Conflict` node); vague phrases like `"currently"` with `temporal_precision="unknown"` trigger `FLAG` (`pending_review`), preserving active `3.12` intact.

---

## Slide 5 — Phase 5 Context-Aware Hybrid Retrieval & QA
- **14-Intent Query Classifier** (`current_fact`, `historical_fact`, `temporal_range`, `context_specific`, `conflict_inspection`, `dependency_impact`, etc.) with **Target Entity Alignment Guard** to block unrelated vector noise.
- **Point-in-Time Historical Reconstruction:** Query `"Which Python version did Server Demo use in February 2026?"` cleanly reconstructs `[2026-01-01, 2026-06-01)` -> `3.10`.
- **Ablation Proof (`N=120` Queries over `350` Memories):**
  - Vector Only: `9.17%`
  - +Temporal: `25.83%`
  - Full Hybrid + Eligibility + Ranking Pipeline: **`100.0%`** (`MRR=1.0`, `Recall@5=1.0`).

---

## Slide 6 — Benchmark Results vs. Baseline Vector RAG
- **Ingestion & Reasoning (`N=220`, `60/20/20` Split):**
  - Binary Contradiction `F1 = 1.000`, Duplicate `F1 = 1.000`, `0.0%` Incorrect Merges.
  - 8-Class Decision Accuracy: **`100.0%`** (`held_out 44/44`); Subtype Exact Match: `95.0%` (`209/220`).
- **Question Answering Comparison:**
  - **Deterministic (`N=120`):** MemoryMesh `100.0%` vs. Baseline RAG `5.83%` (`+94.17 pp`); `0.0%` unsafe authoritative citations vs. `90.09%`.
  - **Live `gemini-3.5-flash-lite` (`N=10` `held_out`):** MemoryMesh **`100.0%` (`10/10`)** vs. Baseline RAG **`10.0%` (`1/10`)**.
- **Performance & Security:** `36.626 ms` mean warm QA (`41.19 ms` P95), `114.78 ms` retrieval P95 at `2,500` records, `0.0%` HTTP error rate (`160` concurrent requests), **`12 / 12`** adversarial security vectors passed.

---

## Slide 7 — Interactive UI & Live Demo Lab (`/demo` & `/evaluation`)
- **12-Route React 19 Workspace:** Dashboard, Ask MemoryMesh (multi-turn + trace drawer + Citation Evidence Modal), 3-Stage Add Memory Stepper, Explorer, `@xyflow/react` Dependency & Conflict Graph, Timeline, Conflict Center, Decision History Ledger, Live Demo Lab, Evaluation Benchmarks (with JSON/CSV/Markdown exports), System Status, and Secret-Safe Runtime Settings.
- **Zero-Risk Live Demo Lab (`/demo`):** Runs the real extraction, reasoning, and QA pipeline inside an isolated per-session graph + temp ChromaDB directory.

---

## Slide 8 — Honest Engineering Posture & Deployment Readiness
- **Verified Live Today:** FastAPI backend, React production bundle, Playwright Chromium across `12` routes × `5` viewports, live `gemini-3.5-flash-lite` extraction/QA, persistent ChromaDB (`29/30` parity), offline backup/isolated restore, secret-free repository & Git history.
- **Documented Environment Blockers (Not Hidden):** External AuraDB instance returns DNS `NXDOMAIN` (`503` redacted `***:7687` on live Neo4j routes until AuraDB resumes or `local-neo4j` is started), Docker runtime awaits host CLI install, and `git push` awaits direct trusted network outside local HTTPS proxy `127.0.0.1:58593`.
- **Verdict:** Modular, deeply tested, explainable agent memory ready for hackathon demonstration and clean local deployment.
