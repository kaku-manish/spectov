# MemoryMesh — Conflict-Aware Long-Term AI Memory

**Problem Statement ID:** `SNH-AI-03`  
**Current Phase:** Phase 8 — Final Deployment, End-to-End Verification & Hackathon Submission  
**Version:** `0.1.0`

MemoryMesh is an intelligent long-term memory management system for AI agents designed to extract structured facts, resolve entity identities, detect contradictions, reason over validity windows and contexts, compute explainable heuristic confidence breakdowns, apply safe decision workflows across Neo4j and ChromaDB, serve strictly cited grounded question answering, and maintain full version and audit history.

### Architecture Overview
```mermaid
flowchart LR
    UI["React 19 + Vite SPA (:5173)"] -->|"/api/*"| API["FastAPI Backend (:8000)"]
    API --> ENG["Extraction + Phase 4 Reasoning + Phase 5 Retrieval"]
    ENG --> NEO["Neo4j Graph (AuraDB or local-neo4j fallback)"]
    ENG --> CHR["ChromaDB Vector Index (all-MiniLM-L6-v2 CPU)"]
    ENG --> GEM["Google Gemini (gemini-3.5-flash-lite)"]
    API --> DEMO["Isolated Live Demo Lab Sandbox (/demo)"]
```

### Development Roadmap
- **Phase 1 — Environment Setup:** Monorepo scaffolding, validated `.env` configuration, structured JSON logging, health endpoints, Gemini SDK connectivity, Neo4j driver connectivity, ChromaDB persistent storage, and System Status UI.
- **Phase 2 — Database Development:** Authoritative Neo4j knowledge graph schema, Pydantic validation, deterministic entity/context normalization, source provenance registry, temporal `SUPERSEDES` versioning, manual contradictions, `DEPENDS_ON` graph traversal, audit logging (`MemoryEvent`), interactive `@xyflow/react` Memory Graph, Memory Explorer, Timeline, Conflict Center, and synthetic dataset seeder.
- **Phase 3 / 3.1 — AI Extraction, Semantic Matching & Stabilization:** Gemini-powered structured multi-fact & relationship extraction, property normalization, context & precision-preserving temporal extraction, entity resolution, CPU-based `all-MiniLM-L6-v2` embeddings, ChromaDB vector synchronization, prompt-injection hardening, and read-only extraction preview.
- **Phase 4 — Conflict Detection, Temporal Reasoning, Confidence Scoring & Decision Engine:** Context/temporal/duplicate/contradiction/provenance/confidence/dependency engines, 8 intelligent operations (`ADD`, `UPDATE`, `MERGE`, `COEXIST`, `REPLACE`, `REJECT`, `DISPUTE`, `FLAG`), persisted `:MemoryDecision` graph nodes, server-side authority and confirmation guards, interactive Conflict Center resolution workflows, and evaluation benchmark (`evaluate_phase4.py`).
- **Phase 5 — Context-Aware Retrieval and Ask MemoryMesh:** 14-intent query understanding, dual-path Neo4j + ChromaDB hybrid retrieval, temporal `[valid_from, valid_until)` interval reconstruction, context scoping & disambiguation, conflict-aware eligibility filtering, 6-factor explainable ranking, citation-verified Gemini answer synthesis with safe abstention, isolated multi-turn sessions (`ConversationService`), full `AskMemoryMeshPage` UI + `CitationEvidenceModal`, and Baseline RAG comparison (`evaluate_phase5.py`).
- **Phase 6 — Frontend Completion, Interactive Demo Lab & Optimization:** Grouped navigation across `12` routes, `15` reusable UI primitives & toast notifications, Recharts analytics dashboards, sortable Memory Explorer table, relationship-filtered Memory Graph + `GraphLegend`, `/decisions` ledger, isolated `/demo` Live Demo Lab (8 guided steps + custom sandbox + session-only reset), `/evaluation` Baseline RAG comparison charts, and read-only `/settings` runtime view *(initially built on dark navy tokens and subsequently redesigned into the **Neural Atlas** design system in Phase 8 — see [Final UI Transformation Report](file:///d:/spectov/docs/FINAL_UI_TRANSFORMATION_REPORT.md))*.
- **Phase 7 — Integration Testing, Benchmarking & Performance Evaluation:** Disjoint `60/20/20` evaluation datasets (`220` ingestion/decision scenarios, `120` retrieval/QA queries over `350` memories, `12` security vectors), 6-step ablation & fair Baseline Vector RAG comparison (`+94.17 pp` deterministic / `+90.0 pp` live Gemini), scalability (`100`–`2,500` records) & concurrent HTTP load (`0.0%` errors across `160` requests), fault recovery, and complete Phase 7 evaluation reports.
- **Phase 8 — Final Deployment, Neural Atlas UI Transformation & Hackathon Submission (Current):** Full **Neural Atlas** frontend redesign (`#F7F7F2` Porcelain White canvas, `#D5F24B` Electric Lime actions, `#202420` Obsidian typography, `#625BF6` Royal Indigo AI highlights, `#E76F51` Burnt Orange contradictions, bundled `Space Grotesk` / `Plus Jakarta Sans` / `JetBrains Mono` typography, and two-tier contextual `TopNavbar` replacing the permanent left sidebar across all `12` routes), local-first Docker + Nginx manifests (`docker-compose.yml` with explicit `local-neo4j` fallback profile), one-command Windows PowerShell lifecycle (`scripts/setup.ps1`, `start.ps1`, `health-check.ps1`, `start-demo.ps1`, `stop.ps1`), safe graph/vector backup & isolated restore CLI (`backup_restore.py`), repository/history secret scan (`security_secret_scan.py`), **`132 / 132` passing pytest tests**, Playwright 12-route visual & 5-viewport E2E verification, and complete hackathon submission documentation.

> **Scope & Operational Boundary Note (Phase 5):** `Ask MemoryMesh` QA (`POST /api/query` and `/api/conversations/{id}/messages`) is strictly **read-only** on factual knowledge graph storage (`allow_general_knowledge_fallback=false`), enforces citation validation against retrieved evidence IDs, and requires an active reachable Neo4j instance to serve live graph-backed answers.

---

## 1. Technology Stack & Verified Versions

### Backend (Python `3.11.9`)
| Package | Verified Version | Purpose |
| --- | --- | --- |
| `fastapi` | `0.165.0` | Modular REST API and Swagger/OpenAPI docs |
| `uvicorn` | `0.54.0` | ASGI server |
| `pydantic` | `2.14.4` | Schema and configuration validation |
| `python-dotenv` | `1.2.4` | `.env` environment loading |
| `google-genai` | `3.6.1` | Official Google Gemini SDK (connectivity + JSON extraction) |
| `neo4j` | `6.4.1` | Official Neo4j Python driver & ACID transactions |
| `truststore` | `0.10.5` | OS trust store injection for AuraDB `neo4j+s://` TLS on Windows |
| `chromadb` | `1.5.9` | Persistent local vector store (`memory_embeddings` collection) |
| `sentence-transformers` | `6.3.0` | CPU text embeddings (`all-MiniLM-L6-v2`, 384 dims) |
| `numpy` | `2.4.6` | Vector math & cosine similarity helpers |
| `python-dateutil` | `4.0.0` | Date expression parsing |
| `httpx` | `0.28.1` | HTTP client / ASGI test support |
| `pytest` | `9.2.0` | Automated unit, integration & evaluation test suite |

### Frontend (Node.js `v24.16.0` / npm `11.6.2`)
| Package | Verified Version (`frontend/package.json`) | Purpose |
| --- | --- | --- |
| `react` / `react-dom` | `^19.0.0` | UI runtime |
| `vite` | `^6.1.0` | Frontend build tool & dev server |
| `tailwindcss` / `@tailwindcss/vite` | `^4.0.0` | Neural Atlas Porcelain (`#F7F7F2`), Obsidian (`#202420`), Electric Lime (`#D5F24B`), Royal Indigo (`#625BF6`), Burnt Orange (`#E76F51`) styling |
| `@fontsource/space-grotesk`, `plus-jakarta-sans`, `jetbrains-mono` | `^5.3.0` | Bundled local Neural Atlas headings, body & monospace fonts |
| `react-router-dom` | `^7.1.5` | Client-side routing across all `12` contextual top-bar routes |
| `axios` | `^1.7.9` | HTTP API client |
| `lucide-react` | `^0.475.0` | Icon library |
| `recharts` | `^3.11.3` | Benchmark & analytics data visualizations |
| `@xyflow/react` | `^13.0.3` | Interactive React Flow knowledge graph viewer |

---

## 2. Project Folder Structure

```text
spectov/ (MemoryMesh root)
├── backend/
│   ├── main.py                         # FastAPI app factory, CORS, lifespan & routers
│   ├── config.py                       # Pydantic + dotenv validated settings
│   ├── requirements.txt                # Pinned Python 3.11 dependencies
│   ├── pytest.ini                      # Pytest discovery config
│   ├── .env.example                    # Backend environment template
│   ├── prompts/
│   │   └── memory_extraction.txt       # Dedicated Gemini extraction system prompt
│   ├── engines/
│   │   ├── extraction.py               # Gemini JSON extraction + prompt-injection guards
│   │   ├── entity_resolution.py        # Canonical, alias, lexical & semantic entity matching
│   │   ├── property_normalization.py   # Configurable snake_case property alias registry
│   │   ├── context_extraction.py       # Explicit context normalization (no guessing)
│   │   ├── temporal_extraction.py      # Precision-preserving date & relative time parser
│   │   └── semantic_matching.py        # Cosine distance conversion & candidate comparison
│   ├── database/
│   │   ├── neo4j_db.py                 # Neo4j driver, sessions & ACID transactions
│   │   ├── chroma_db.py                # Persistent ChromaDB client & vector query/upsert
│   │   ├── schema_init.py              # Idempotent Neo4j constraints & indexes
│   │   └── graph_queries.py            # Parameterized Cypher queries
│   ├── models/                         # Status, memory, entity, source, context, conflict, extraction, analysis, semantic_search, relationship
│   ├── repositories/                   # Neo4j repository data-access layer
│   ├── services/
│   │   ├── gemini_service.py           # Gemini connectivity & bounded-retry JSON generation
│   │   ├── embedding_service.py        # Thread-safe SentenceTransformer CPU encoder
│   │   ├── memory_analysis_service.py  # Read-only analysis preview & idempotent confirmation
│   │   ├── semantic_search_service.py  # Hybrid ChromaDB + Neo4j semantic retrieval
│   │   ├── vector_index_service.py     # ChromaDB indexing, backfill & reconciliation
│   │   ├── memory_service.py           # Validation, temporal versioning & archive logic
│   │   ├── entity_service.py           # Entity normalization, aliases & DEPENDS_ON
│   │   ├── source_service.py           # Source provenance registry
│   │   ├── graph_service.py            # Conflicts, graph, timeline & dashboard metrics
│   │   └── audit_service.py            # Transactional MemoryEvent builders
│   ├── routes/
│   │   ├── health.py                   # /api/health, /api/status*, /api/index/*
│   │   ├── analysis.py                 # /api/memory/analyze, /api/memory/confirm, /api/analysis/{id}
│   │   ├── search.py                   # /api/search/semantic, /api/search/related
│   │   ├── memory.py                   # /api/memory/*
│   │   ├── entity.py                   # /api/entities/* (including /resolve)
│   │   ├── source.py                   # /api/sources/*
│   │   ├── conflict.py                 # /api/conflicts*
│   │   ├── graph.py                    # /api/graph*, /api/vector/reconcile
│   │   └── timeline.py                 # /api/timeline/*, /api/dashboard
│   ├── scripts/
│   │   ├── initialize_database.py      # Idempotent Neo4j + ChromaDB initialization CLI
│   │   ├── seed_database.py            # Idempotent synthetic dataset loader CLI
│   │   ├── backfill_embeddings.py      # Batch embed pending/stale Neo4j memories into ChromaDB
│   │   ├── reconcile_vector_index.py   # Inspect Neo4j <-> ChromaDB sync state
│   │   ├── backup_restore.py           # Safe JSON snapshot backup, integrity verify & isolated restore CLI
│   │   ├── security_secret_scan.py     # Repository & Git history secret scan CLI
│   │   └── run_phase7_evaluation.py    # Phase 7 benchmark harness (220 ingests, 120 QA, scaling, load, security)
│   ├── Dockerfile                      # Non-root FastAPI container build
│   ├── .env.local-neo4j.example        # Explicit local Neo4j Community Edition fallback template
│   ├── utils/                          # Structured logger, exception handlers, status helpers
│   └── tests/                          # Unit, integration, security, held-out & Phase 8 E2E tests
├── frontend/
│   ├── Dockerfile                      # Multi-stage React/Vite + Nginx container build
│   ├── nginx.conf                      # SPA routing & /api/* reverse proxy config
│   ├── public/favicon.svg
│   ├── .env.example
│   ├── package.json
│   ├── vite.config.js
│   ├── run_phase8_e2e.py               # Playwright E2E runner across all 12 routes & 5 viewports
│   └── src/
│       ├── components/                 # TopNavbar, BrandLogo, StatusBadge, MemoryStatusBadge, RelatedMemoryComparison, ServiceCard, MetricCard, PageHeader, common/*
│       ├── layouts/AppLayout.jsx       # Sticky contextual top-bar shell + Atlas footer
│       ├── hooks/useSystemStatus.js    # Connectivity, index status & dashboard hook
│       ├── services/                   # apiClient.js, statusService.js, memoryService.js, reasoningService.js, queryService.js, phase6Service.js
│       ├── utils/                      # formatters.js, navigation.js, phase4Formatters.js, phase6Helpers.js
│       └── pages/                      # Dashboard, AskMemoryMesh, AddMemory, MemoryExplorer, MemoryGraph, ConflictCenter, MemoryTimeline, DecisionHistory, LiveDemo, Evaluation, SystemStatus, Settings
├── scripts/
│   ├── setup.ps1                       # First-time setup (venv, deps, non-destructive .env initialization)
│   ├── start.ps1                       # One-command backend + frontend startup with proxy-safe health waits
│   ├── stop.ps1                        # Clean PID-verified workspace shutdown
│   ├── health-check.ps1                # Live dependency, evaluation cache & frontend probe
│   └── start-demo.ps1                  # One-command isolated Live Demo Lab + optional 8-step walkthrough
├── data/
│   ├── sample_memories.json            # 30 graph records + synthetic multi-domain fixtures
│   └── local_demo_backup.json          # Verified portable local snapshot backup for offline/recovery verification
├── evaluation/
│   ├── datasets/                       # Frozen 60/20/20 split datasets (phase7-v1.0)
│   └── results/                        # Persisted Phase 7 benchmark & baseline comparison JSON/CSV artifacts
├── docs/                               # Phase 3.1 - Phase 8 architecture, test & deployment reports + screenshots
├── docker-compose.yml                  # Local-first Compose stack + explicit local-neo4j profile
├── .dockerignore
├── .gitignore
└── README.md
```

---

## 3. Phase 3 AI Extraction & Semantic Architecture

### Gemini Extraction Workflow (`POST /api/memory/analyze` → `POST /api/memory/confirm`)
1. **Read-only Extraction:** `ExtractionEngine` loads `backend/prompts/memory_extraction.txt`, wraps the user's statement inside `<USER_STATEMENT_DATA>` delimiters (preventing prompt-injection instructions from overriding extraction rules), and requests structured JSON from Gemini via `google-genai`.
2. **Post-Processing & Guardrails:**
   - **Property Normalization:** `PropertyNormalizationEngine` maps variants (`Python Runtime Version` → `python_version`, `Preferred Language` → `preferred_language` (`multi_valued`)) while converting unfamiliar attributes cleanly into `snake_case` without forcing unrelated categories.
   - **Context Extraction:** `ContextExtractionEngine` normalizes explicitly stated contexts (`env: prod` → `environment: production`) and leaves unspecified contexts empty (`{}`) without guessing.
   - **Temporal Extraction:** `TemporalExtractionEngine` resolves explicit dates (`June 1, 2026` → `2026-06-01`, precision `day`), preserves partial precision (`October 2026` → `2026-10`, precision `month`), resolves relative expressions (`today`, `yesterday`, `last week`) in `APP_TIMEZONE` (`Asia/Kolkata`), and flags vague expressions (`recently`, `previously`) as `unknown` + `valid_from` in `missing_fields`.
   - **Epistemic Preservation:** Preserves `uncertain` (`"I think..."`, `"might"`), `negated` (`"does not use..."`), `conditional`, and `scheduled` assertions without turning them into authoritative facts.
3. **Entity Resolution:** `EntityResolutionEngine` searches Neo4j entities via normalized exact match → registered aliases → lexical candidates → optional embedding cosine similarity, requesting confirmation whenever ambiguous and never auto-merging unrelated entities.
4. **Semantic Matching & Related Candidates:** `SemanticSearchService` embeds incoming text using `sentence-transformers/all-MiniLM-L6-v2` (384-d CPU normalized vectors), searches ChromaDB `memory_embeddings` (cosine space), merges deterministic Neo4j entity/property lookups, converts cosine distance `d` via `1 - d`, and classifies candidates (`exact_match_candidate`, `semantic_duplicate_candidate`, `differing_value_candidate`, `different_context_candidate`, `related_candidate`, `ambiguous_entity_candidate`).
5. **User Confirmation & Persistence:** `POST /api/memory/confirm` verifies the non-expired `analysis_id` and unique `idempotency_key`, persists confirmed memories in Neo4j as `pending_review` (preserving existing `current` records), creates confirmed `DEPENDS_ON` relationships, generates real embeddings, and upserts vectors into ChromaDB. Neo4j remains authoritative even if vector indexing fails (`vector_status = "index_failed"`).

---

## 4. Environment Configuration & Installation (Windows PowerShell)

### 1. Create Environment Files
```powershell
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env
```

`backend\.env` supports:
```env
APP_NAME=MemoryMesh
APP_VERSION=0.1.0
APP_ENV=development

HOST=127.0.0.1
PORT=8000

GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite

NEO4J_URI=neo4j+s://your_instance.databases.neo4j.io
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_neo4j_password_here
# Leave blank for driver home database (recommended for AuraDB & local Neo4j)
NEO4J_DATABASE=

CHROMA_PATH=./storage/chroma
FRONTEND_URL=http://localhost:5173

EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
EMBEDDING_DEVICE=cpu
EMBEDDING_BATCH_SIZE=32
SEMANTIC_TOP_K=5
SEMANTIC_RELATED_THRESHOLD=0.65
SEMANTIC_STRONG_THRESHOLD=0.85
APP_TIMEZONE=Asia/Kolkata
MAX_EXTRACTION_INPUT_CHARS=4000
MAX_EXTRACTED_FACTS=15
```

### 2. Backend Setup (Python 3.11)
```powershell
cd d:\spectov\backend
C:\Users\<username>\AppData\Local\Programs\Python\Python311\python.exe -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
```

### 3. Frontend Setup
```powershell
cd d:\spectov\frontend
npm.cmd install
```

---

## 5. Database Initialization, Seeding, Backfill & Reconciliation

```powershell
cd d:\spectov

# 0. Verify live service connections (Gemini, Neo4j AuraDB, ChromaDB)
.\backend\.venv\Scripts\python.exe -m backend.tests.verify_live_connections

# 1. Initialize Neo4j constraints/indexes and ChromaDB memory_embeddings collection
.\backend\.venv\Scripts\python.exe -m backend.scripts.initialize_database

# 2. Optional: Seed 30 synthetic demonstration records (idempotent)
.\backend\.venv\Scripts\python.exe -m backend.scripts.seed_database

# 3. Backfill real 384-d embeddings into ChromaDB for pending_index / stale Neo4j records
.\backend\.venv\Scripts\python.exe -m backend.scripts.backfill_embeddings

# 4. Inspect Neo4j <-> ChromaDB vector synchronization report
.\backend\.venv\Scripts\python.exe -m backend.scripts.reconcile_vector_index
```

---

## 6. Running the Application (One-Command Startup & Docker)

### One-Command Windows Native Startup (Verified Live)
```powershell
cd d:\spectov

# First-time setup (preserves any existing .env credentials and storage)
.\scripts\setup.ps1

# Start FastAPI (:8000) + Vite (:5173) cleanly
.\scripts\start.ps1

# Check live backend, Gemini, Neo4j, ChromaDB, Embeddings & Evaluation health
.\scripts\health-check.ps1

# Launch isolated Live Demo Lab session (add -RunWalkthrough to test all 8 guided steps)
.\scripts\start-demo.ps1 -RunWalkthrough

# Stop ONLY MemoryMesh backend & frontend processes cleanly
.\scripts\stop.ps1
```

### Manual Development Commands
```powershell
# Terminal 1 — FastAPI Backend (from repo root d:\spectov)
.\backend\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — React + Vite Frontend
npm.cmd --prefix frontend run dev
```

### Docker Compose Deployment (Configuration Ready; Unverified on Local Host Without Docker CLI)
```powershell
# Standard deployment reading backend/.env (e.g., AuraDB):
docker compose up -d --build

# Explicit local Neo4j Community Edition fallback profile (127.0.0.1:7687 only):
$env:LOCAL_NEO4J_PASSWORD = "<SET_STRONG_LOCAL_PASSWORD>"
docker compose --profile local-neo4j up -d --build
```

- Frontend UI: `http://localhost:5173`
- Live Demo Lab: `http://localhost:5173/demo`
- System Evaluation: `http://localhost:5173/evaluation`
- Backend Swagger Docs: `http://127.0.0.1:8000/docs`

### Backup, Integrity Check & Isolated Restore Verification
```powershell
.\backend\.venv\Scripts\python.exe -m backend.scripts.backup_restore verify --offline-sample data/sample_memories.json
.\backend\.venv\Scripts\python.exe -m backend.scripts.backup_restore backup --output backups/memorymesh_snapshot.json --fallback-sample data/sample_memories.json
.\backend\.venv\Scripts\python.exe -m backend.scripts.backup_restore restore-isolated --input data/local_demo_backup.json --target-chroma-dir "$env:TEMP\mm_restore_verify"
```

### Common Troubleshooting (Windows & Live Services)
- **AuraDB `SSLCertVerificationError`:** `Neo4jDatabase.initialize()` automatically calls `truststore.inject_into_ssl()` when `truststore` is installed so `neo4j+s://` TLS verifies against Windows root certificates.
- **AuraDB `DatabaseNotFound` (`neo4j` does not exist):** Leave `NEO4J_DATABASE=` blank in `backend/.env` or set it to your Aura instance ID so the driver uses its home database automatically.
- **Gemini `404 NOT_FOUND` or transient `503`:** Use `GEMINI_MODEL=gemini-3.5-flash-lite` (verified live); `GeminiService` caches healthy status checks (`60s` TTL) to conserve quota and retries transient `429`/`503` responses with exponential backoff and jitter. Use `?refresh=true` (or the UI **Test** button) for an immediate uncached live check.
- **ChromaDB Persistence Path:** Configured relative paths resolve anchored to `BACKEND_DIR` (`backend/storage/chroma`), remaining consistent regardless of the working directory used to launch Uvicorn.
- **Security:** Keep `backend/.env` and `frontend/.env` excluded via `.gitignore`; never commit real API keys or database passwords.

---

## 7. Phase 3 & Phase 4 API Endpoints

- **AI Analysis:** `POST /api/memory/analyze`, `POST /api/memory/confirm`, `GET /api/analysis/{analysis_id}`
- **Semantic Search:** `POST /api/search/semantic`, `POST /api/search/related`
- **Phase 4 Reasoning & Policy:** `POST /api/reasoning/evaluate`, `GET /api/reasoning/policies`, `GET /api/reasoning/pending`, `GET /api/memory/{memory_id}/confidence`, `GET /api/memory/{memory_id}/impact`
- **Phase 4 Decisions & Conflicts:** `GET /api/decisions`, `GET /api/decisions/{decision_id}`, `POST /api/decisions/{decision_id}/apply`, `GET /api/conflicts/{conflict_id}/evaluate`, `POST /api/conflicts/{conflict_id}/resolve`
- **Entity Resolution:** `POST /api/entities/resolve`
- **Embeddings & Index:** `GET /api/status/embeddings`, `GET /api/index/status`, `POST /api/index/backfill`, `GET /api/vector/reconcile`

### Phase 4 & Phase 5 CLI Evaluation & Benchmark Commands
```powershell
cd d:\spectov
.\backend\.venv\Scripts\python.exe -m backend.scripts.evaluate_phase4
.\backend\.venv\Scripts\python.exe -m backend.scripts.evaluate_pending_memories --limit 50
.\backend\.venv\Scripts\python.exe -m backend.scripts.evaluate_phase5 --json
```

### Phase 5 API Endpoints (`Ask MemoryMesh` & Evidence QA)
- **Grounded Question Answering:** `POST /api/query`, `POST /api/query/retrieve`, `GET /api/query/{query_id}/trace`
- **Citation Provenance & History:** `GET /api/memory/{memory_id}/evidence`
- **Multi-Turn Sessions (Isolated):** `POST /api/conversations`, `GET /api/conversations`, `GET /api/conversations/{conversation_id}`, `POST /api/conversations/{conversation_id}/messages`, `DELETE /api/conversations/{conversation_id}`

### Example: `POST /api/memory/analyze`
**Request:**
```json
{
  "text": "Server A migrated from Python 3.10 to Python 3.12 in production on June 1, 2026.",
  "source_id": "SRC001"
}
```
**Response (excerpt):**
```json
{
  "analysis_id": "ANL-9F4A2C1B7E0D",
  "status": "review_required",
  "extracted_facts": [
    {
      "entity": "Server A",
      "property": "python_version",
      "value": "3.12",
      "previous_value": "3.10",
      "context": { "environment": "production" },
      "valid_from": "2026-06-01",
      "temporal_precision": "day",
      "assertion_type": "affirmed"
    }
  ],
  "related_memories": [
    {
      "existing_memory_id": "M001",
      "existing_value": "3.10",
      "same_entity": true,
      "same_property": true,
      "context_match": true,
      "value_match": false,
      "classification": "differing_value_candidate",
      "note": "Requires Phase 4 reasoning"
    }
  ]
}
```

### Example: `POST /api/search/semantic`
**Request:**
```json
{
  "query": "What software runtime is Server A using?",
  "top_k": 5
}
```

### Phase 6 & Phase 7 API Endpoints (Demo Lab, Evaluation Exports & Runtime Settings)
- **Isolated Live Demo Lab:** `POST /api/demo/sessions`, `GET /api/demo/sessions/{session_id}`, `POST /api/demo/sessions/{session_id}/analyze`, `POST /api/demo/sessions/{session_id}/confirm`, `POST /api/demo/sessions/{session_id}/ask`, `POST /api/demo/sessions/{session_id}/reset`
- **Measured Benchmarks & Exports:** `GET /api/evaluation/latest`, `POST /api/evaluation/run`, `GET /api/evaluation/export?format=json|csv|markdown`
- **Read-Only Runtime Policy Metadata:** `GET /api/settings/runtime`

---

## 8. Testing, Benchmarking & Verification

### Automated Regression, Integration, Held-Out & Security Suite (`132 / 132` Passing)
```powershell
cd d:\spectov
.\backend\.venv\Scripts\pytest.exe -c backend\pytest.ini backend\tests -v --tb=short
```
Latest post-edit execution: **`132 passed` (`0` failed, `0` skipped) in `216.65s` (`0:03:36`)**.

### Reproducible Phase 7 Benchmark Pipeline
```powershell
cd d:\spectov
# Deterministic full suite (220 ingestion + 120 QA + 100..2500 scaling + 1..20 threads + 12 security vectors)
.\backend\.venv\Scripts\python.exe -m backend.scripts.run_phase7_evaluation

# Optional bounded live Gemini comparison sample (requires GEMINI_API_KEY)
.\backend\.venv\Scripts\python.exe -m backend.scripts.run_phase7_evaluation --live-gemini
```

Key verified Phase 7 results ([phase7_summary.json](file:///d:/spectov/evaluation/results/phase7_summary.json), isolated graph/vector stores + bounded live `gemini-3.5-flash-lite`):
- **Contradiction & Duplicate Detection (`N=220`):** Binary Contradiction `F1 = 1.000`, Duplicate `F1 = 1.000`, Incorrect Merge Rate `0.0%`, Conflict Subtype Exact Match `95.0%` (`209/220`; `11` CMDB-vs-docs correction cases labeled `SOURCE_DISAGREEMENT` while still selecting `REPLACE`).
- **8-Class Decision Engine & State Integrity (`N=220`):** `100.0%` overall and `held_out` (`44/44`) classification accuracy, `100.0%` post-apply graph/vector integrity, `0` unsafe replaces.
- **Retrieval & 6-Step Ablation (`N=120` Queries / `350` Memories):** `MRR = 1.000`, `Recall@5 = 1.000`; ablation progressed from `9.17%` (vector-only) to `100.0%` (full pipeline).
- **MemoryMesh vs Baseline Vector RAG:** `100.0%` vs `5.83%` deterministic factual correctness (`+94.17 pp`, `0.0%` unsafe auth citations vs `90.09%`, `33.341 ms` mean QA / `40.18 ms` P95; isolated warm QA `36.626 ms` mean / `41.19 ms` P95); live `gemini-3.5-flash-lite` sample (`N=10` held-out) achieved `100.0%` (`10/10`) vs `10.0%` (`1/10`) factual correctness (`77.78%` strict citation match vs `88.89%`).
- **Scalability, Concurrency & Security:** `114.78 ms` full retrieval P95 at `2,500` records; `0.0%` HTTP errors (`0/160`) across `1–20` concurrent threads; `12/12` adversarial security & isolation checks passed; repository & Git history secret scan (`333` files) returned `passed: true`.

### Frontend Production Build & Playwright Phase 8 E2E
```powershell
cd d:\spectov
npm.cmd --prefix frontend run build
.\backend\.venv\Scripts\python.exe frontend\run_phase8_e2e.py
.\backend\.venv\Scripts\python.exe -m backend.scripts.security_secret_scan
```
- **Production Vite Build:** Passed (`0` errors, `20.85s`, `2357` modules transformed, bundled `@fontsource` fonts).
- **Playwright Phase 8 & Neural Atlas Browser Verification:** Passed (`ALL_PHASE8_E2E_CHECKS_PASSED`) with live Chromium design telemetry (`Porcelain #F7F7F2`, `Obsidian #202420`, active `Space Grotesk` / `Plus Jakarta Sans` / `JetBrains Mono`, contextual top navbar, zero left sidebar, zero console/page errors) across all `12` routes (`/` through `/settings`), `8` Demo Lab steps + unseen multi-domain `Add Fact` / `Ask Sandbox` (`Cold Vault Zurich` `-20C`) + reset, `/evaluation` exports (`JSON`, `CSV`, `Markdown`), `/status` live diagnostics, and `<=4px` overflow across `5` viewports (`1920`, `1440`, `1366`, `768`, `390`).

---

## 9. Documentation, Verified Screenshots & Known Limitations
- **Final Submission & UI Transformation Reports:** [Final UI Transformation Report](file:///d:/spectov/docs/FINAL_UI_TRANSFORMATION_REPORT.md), [Phase 8 Final Report](file:///d:/spectov/docs/PHASE_8_FINAL_REPORT.md), [Final Project Report](file:///d:/spectov/docs/FINAL_PROJECT_REPORT.md), [Database Schema](file:///d:/spectov/docs/DATABASE_SCHEMA.md), [Hackathon Presentation](file:///d:/spectov/docs/HACKATHON_PRESENTATION.md), [Demo Video Script](file:///d:/spectov/docs/DEMO_VIDEO_SCRIPT.md), [Submission Checklist](file:///d:/spectov/docs/SUBMISSION_CHECKLIST.md), [Phase 8 Deployment Guide](file:///d:/spectov/docs/PHASE_8_DEPLOYMENT_GUIDE.md), [Phase 8 Final Validation & Security Report](file:///d:/spectov/docs/PHASE_8_FINAL_VALIDATION_AND_SECURITY_REPORT.md).
- **Phase 7 Engineering Reports:** [Test Strategy](file:///d:/spectov/docs/PHASE_7_TEST_STRATEGY.md), [Dataset Documentation](file:///d:/spectov/docs/PHASE_7_DATASET_DOCUMENTATION.md), [Evaluation Report](file:///d:/spectov/docs/PHASE_7_EVALUATION_REPORT.md), [Baseline Comparison](file:///d:/spectov/docs/PHASE_7_BASELINE_COMPARISON.md), [Performance Report](file:///d:/spectov/docs/PHASE_7_PERFORMANCE_REPORT.md), [Security Report](file:///d:/spectov/docs/PHASE_7_SECURITY_REPORT.md), [Defect Log](file:///d:/spectov/docs/PHASE_7_DEFECT_LOG.md), and [Phase 7 Progress & Readiness Report](file:///d:/spectov/docs/PHASE_7_PROGRESS_REPORT.md).
- **Captured Application Screenshots:** [Before Dashboard](file:///d:/spectov/docs/screenshots/before_dashboard.png), [Dashboard](file:///d:/spectov/docs/screenshots/after_dashboard.png), [System Status](file:///d:/spectov/docs/screenshots/after_status.png), [Evaluation](file:///d:/spectov/docs/screenshots/after_evaluation.png), [Live Demo Lab](file:///d:/spectov/docs/screenshots/after_demo_lab.png).
- **External AuraDB & Docker Boundaries:** Configured AuraDB host `a8592f19.databases.neo4j.io:7687` returned `DNS NXDOMAIN`; Neo4j-backed endpoints cleanly return redacted `503 Service Unavailable` (`***:7687`) while isolated Demo Lab, Evaluation, and isolated backup/restore operate independently. Docker (`docker compose up -d --build` and `--profile local-neo4j`) manifests are provided and audited for secret exclusions, but runtime container execution could not be executed locally because Docker CLI is not installed on this Windows machine.
- **Trusted Single-User Demonstration Scope:** Authentication/RBAC, multi-tenant partitioning, and GPU/batched embedding workers (beyond synchronous CPU concurrency tiers) are scoped outside this trusted local prototype.
