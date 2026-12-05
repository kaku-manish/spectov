# MemoryMesh — Final Project Report (`SNH-AI-03`)

**Project Title:** MemoryMesh — Conflict-Aware Long-Term AI Memory  
**Problem Statement ID:** `SNH-AI-03`  
**Version:** `0.1.0`  
**Workspace:** `d:\spectov`

---

## 1. Executive Summary

Standard LLM vector-RAG memory stores retrieve text snippets purely by embedding similarity, silently conflating superseded facts, conflicting sources, and distinct deployment contexts (`production` vs. `development`) into outdated or fabricated answers. **MemoryMesh** solves this by treating agent memory as a **conflict-aware, temporally versioned, context-scoped, provenance-tracked knowledge graph** synchronized with a derived semantic vector index.

Developed across Phases 1–8, MemoryMesh implements:
- Structured multi-fact LLM extraction (`gemini-3.5-flash-lite`) hardened against prompt injection (`<USER_STATEMENT_DATA>` delimiters).
- Deterministic normalization for entities, snake-case properties, version strings (`"3.10" != "3.1"`), contexts, and temporal expressions.
- A 14-step deterministic **Phase 4 Reasoning & Decision Engine** selecting among 8 explicit memory operations (`ADD`, `UPDATE`, `MERGE`, `COEXIST`, `REPLACE`, `REJECT`, `DISPUTE`, `FLAG`) with human-confirmation gating and atomic transaction semantics.
- A 14-intent **Phase 5 Context-Aware Hybrid Retrieval & Grounded QA Pipeline** (`Ask MemoryMesh`) that remains strictly read-only, reconstructs point-in-time historical truth (`[valid_from, valid_until)`), rejects hallucinated citations (`ALLOW_GENERAL_KNOWLEDGE_FALLBACK=false`), and safely abstains when verified evidence is absent.
- A 12-route React 19 + Tailwind CSS v4 workspace including an isolated `/demo` Live Demo Lab and `/evaluation` analytics dashboard backed by an automated evaluation benchmark (`220` ingestion cases, `120` QA queries across `350` memories, `12` security vectors).

---

## 2. System Architecture & Engineering Stack

- **Backend:** Python `3.11.9`, FastAPI `0.165.0`, Uvicorn `0.54.0`, Pydantic `2.14.4`, Neo4j Driver `6.4.1`, ChromaDB `1.5.9`, `sentence-transformers` `6.3.0` (`all-MiniLM-L6-v2` CPU, 384-d), `google-genai` `3.6.1` (`gemini-3.5-flash-lite`).
- **Frontend:** React `19` (`react` `^19.0.0`), Vite `6`, Tailwind CSS `4`, `@fontsource/{space-grotesk,plus-jakarta-sans,jetbrains-mono}`, React Router `7`, `@xyflow/react` `^13.0.3`, Recharts, Lucide React `^0.475.0`.
- **Deployment & Ops:** Local-first Docker Compose ([docker-compose.yml](file:///d:/spectov/docker-compose.yml)) with Nginx reverse proxy and explicit `--profile local-neo4j`, native Windows PowerShell scripts under [scripts/](file:///d:/spectov/scripts/start.ps1), and safe CLI snapshot/isolated-restore tooling ([backup_restore.py](file:///d:/spectov/backend/scripts/backup_restore.py)).

See full architecture guides:
- [Phase 4 Architecture](file:///d:/spectov/docs/PHASE_4_ARCHITECTURE.md)
- [Phase 5 Architecture](file:///d:/spectov/docs/PHASE_5_ARCHITECTURE.md)
- [Database Schema](file:///d:/spectov/docs/DATABASE_SCHEMA.md)
- [UI/UX & Frontend Guide](file:///d:/spectov/docs/PHASE_6_UI_UX_GUIDE.md)
- [Final UI Transformation Report](file:///d:/spectov/docs/FINAL_UI_TRANSFORMATION_REPORT.md)

---

## 3. Core Capabilities Delivered Across Phases 1–8

### 3.1 Ingestion, Contradiction Detection & 8-Class Decisions (Phases 3–4)
1. **Context, Temporal & Duplicate Reasoning:** Distinguishes genuine environment differences (`production` vs. `development` -> `COEXIST`) and explicit migrations (`"migrated from 3.10 to 3.12 on June 1, 2026"` -> `UPDATE` with `SUPERSEDES` and `historical` closing `valid_until`) from semantic duplicates (`MERGE`) and temporal overlaps (`DISPUTE`).
2. **Conservative Ambiguity Protection (`FLAG` vs. `DISPUTE`):** When a claim contains ambiguous temporal wording such as `"currently"` without a concrete effective date (`temporal_precision="unknown"`, `valid_from=null`), `DecisionEngine` Step 3 (`STEP3_AMBIGUOUS_TEMPORAL_DATE` in [decision.py](file:///d:/spectov/backend/engines/decision.py)) conservatively assigns `FLAG` (`pending_review`, `conflict_type=PARTIAL_INFORMATION`) rather than overwriting verified state. When concrete overlapping dates exist alongside stronger authoritative evidence, `DISPUTE` is selected and a `Conflict` node is registered. Both behaviors are locked in by [test_phase8_task2_flag_vs_dispute.py](file:///d:/spectov/backend/tests/integration/test_phase8_task2_flag_vs_dispute.py).
3. **Provenance & Confirmation Guardrails:** Server-side `SourceResponse` reliability metadata (`0.95` official CMDB vs. `0.35` unverified chat -> `REJECT`) cannot be spoofed by claim wording; `REPLACE` mutations require `confirm_replace=true` and verified source privileges.

### 3.2 Hybrid Retrieval & Grounded Question Answering (Phase 5)
1. **Intent Classification & Entity Alignment:** 14 structured intents paired with an entity alignment guard so unrelated vector hits never contaminate unknown entities (e.g., `"Cold Vault Zurich"` or `"Dr. Priya Nair"`).
2. **Temporal & Context Eligibility Filtering:** Reconstructs point-in-time answers via `[valid_from, valid_until)`, suppresses `archived` / `rejected` claims from factual answers while surfacing `pending_review` / open conflict warnings transparently, and prompts clarification on multi-context collisions.
3. **Strict Citation Verification & Abstention:** Every inline `[M...]` citation and `cited_memory_ids` list is validated against `permitted_memory_ids` with correction retry and deterministic fallback ([citation_validation_service.py](file:///d:/spectov/backend/services/citation_validation_service.py)).

### 3.3 Neural Atlas UI, Live Demo Lab & Evaluation Analytics (Phases 6–8)
- **Visual Identity & Navigation (`Neural Atlas`):** Redesigned across all `12` routes and shared primitives in [index.css](file:///d:/spectov/frontend/src/index.css) and [TopNavbar.jsx](file:///d:/spectov/frontend/src/components/TopNavbar.jsx) (replacing the earlier Phase 6–7 dark navy left sidebar): Porcelain White (`#F7F7F2`) dot-grid canvas, Electric Lime (`#D5F24B`) primary actions, Obsidian (`#202420`) ink & structural borders, Royal Indigo (`#625BF6`) AI highlights, Burnt Orange (`#E76F51`) contradiction markers, and bundled `Space Grotesk` / `Plus Jakarta Sans` / `JetBrains Mono` typography ([FINAL_UI_TRANSFORMATION_REPORT.md](file:///d:/spectov/docs/FINAL_UI_TRANSFORMATION_REPORT.md)).
- **Isolated `/demo` Lab:** Dedicated per-session `InMemoryGraphState` + temporary ChromaDB directory supporting the 8-step guided scenario, custom multi-domain ingestion/QA (`Cold Vault Zurich`), live `@xyflow/react` inspection, and one-click session-scoped reset.

---

## 4. Measured Phase 7 Benchmark Summary

All benchmark runs reported below are saved under `evaluation/results/` ([phase7_summary.json](file:///d:/spectov/evaluation/results/phase7_summary.json)) and executed against isolated `InMemoryGraphState` + temporary ChromaDB stores (with bounded live `gemini-3.5-flash-lite` runs explicitly labeled):

| Benchmark Dimension | Dataset / Scope | Measured Result | Conditions / Notes |
| --- | --- | --- | --- |
| **Contradiction Detection** | `N=220` (`held_out=44`) | Binary `Precision=1.0`, `Recall=1.0`, `F1=1.0`; Subtype Exact Match `95.0%` (`209/220`) | Isolated graph+vector; `11` CMDB correction cases labeled `SOURCE_DISAGREEMENT` while still predicting `REPLACE` |
| **8-Class Decision Engine** | `N=220` (`held_out=44`) | `100.0%` Accuracy (`macro_f1=1.0`, `held_out 44/44`); State Integrity `100.0%` | All 8 ops covered (`ADD..FLAG`); `0` unsafe replaces |
| **Duplicate Detection** | `N=220` | `Precision=1.0`, `Recall=1.0`, `F1=1.0`; Incorrect Merge Rate `0.0%` | Independent corroboration vs. same-source repeat separated (`avg confidence 0.908` vs `0.765` vs `0.4036` weak) |
| **Temporal & Context Reasoning** | `N=44` temporal / `N=35` context | `100.0%` Temporal & Context Accuracy (`0` cross-context false contradictions) | `[valid_from, valid_until)` half-open bounds + explicit dimensions |
| **Retrieval & 6-Step Ablation** | `N=120` queries / `350` memories | `MRR=1.0`, `Recall@5=1.0`, `Precision@5=0.9444`, mean `30.547 ms` (`P95 36.2 ms`) | Ablation progression: Vector Only `9.17%` -> Hybrid `7.50%` -> +Temporal `25.83%` -> +Context `25.83%` -> +Conflict `17.50%` -> Full `100.0%` |
| **QA vs. Baseline RAG (Deterministic)** | `N=120` (`held_out=24`) | Correctness `100.0%` vs `5.83%` (`+94.17 pp`); Unsafe Auth Citations `0.0%` vs `90.09%`; Abstention `100.0%` vs `0.0%` | Offline deterministic synthesis; mean QA `33.341 ms` (`P95 40.18 ms`) vs Baseline `18.541 ms` |
| **QA vs. Baseline RAG (Live Gemini)** | `N=10` `held_out` (`gemini-3.5-flash-lite`) | Correctness `100.0%` (`10/10`) vs `10.0%` (`1/10`); Citation Match `77.78%` vs `88.89%`; Unsupported `10.0%` vs `20.0%` | Mean latency `4643.514 ms` (`P95 7501.63 ms`) vs Baseline `4251.977 ms` |
| **Extraction (Mocked & Live Gemini)** | Mocked `N=5` / Live `N=6` | Mocked entity/prop/val `1.0`, temporal `0.4286`, `1.134 ms`; Live `0` API errors, entity/prop/val `0.8`, rel `1.0`, exact_fact `0.4`, mean `2882.132 ms` | Bounded live call sample |
| **Scalability & Concurrency** | `100`–`2,500` records; `1`–`20` threads (`160` reqs) | `2,500`-mem Retrieval P95 `114.78 ms`; `0.0%` HTTP error rate (`15.60` peak RPS at 10 threads; `3237.21 ms` P95 at 20 threads) | CPU `all-MiniLM-L6-v2` serializes above 10 threads |
| **Security & Isolation** | `12` adversarial vectors (`SEC-01`..`12`) | `12 / 12` Passed (`100%`) | Prompt injection, Cypher traversal, XSS, write-via-chat, session isolation, host redaction (`***:7687`) |

---

## 5. Honest Operational Boundaries & Remaining Environment Blockers

1. **External Neo4j AuraDB Unavailable (`DNS NXDOMAIN`):** The configured AuraDB host (`a8592f19.databases.neo4j.io:7687`) failed DNS resolution (`Errno 11001`) during Phase 8 verification, and no local Neo4j Community Edition service or Docker daemon is installed on the host. Primary graph endpoints cleanly return redacted `503` responses without altering `.env` credentials; restoring live Neo4j persistence requires resuming AuraDB or starting local Neo4j using [backend/.env.local-neo4j.example](file:///d:/spectov/backend/.env.local-neo4j.example).
2. **Docker Compose Runtime Unverified Locally:** Manifests (`docker-compose.yml`, `Dockerfile`s, `nginx.conf`, `.dockerignore`s) are complete and secret-safe, but live container builds could not be executed because the `docker` CLI is not installed on this Windows machine.
3. **GitHub Push Blocked by Local Proxy Root CA:** Local proxy `HTTPS_PROXY=http://127.0.0.1:58593` triggers Windows `schannel` error `SEC_E_UNTRUSTED_ROOT (0x80090325)`. Commits are preserved safely on local `main` and ready for standard `git push -u origin main` from a direct network.
4. **Prototype Auth Boundary:** No JWT/OAuth login, RBAC, or multi-tenant isolation is built; intended strictly for trusted loopback demonstration (`127.0.0.1` / `localhost`).

*(See [Phase 8 Final Report](file:///d:/spectov/docs/PHASE_8_FINAL_REPORT.md) for final post-edit test/build/Playwright execution status and submission archive verification.)*
