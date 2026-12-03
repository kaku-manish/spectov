# MemoryMesh — Conflict-Aware Long-Term AI Memory

**Problem Statement ID:** `SNH-AI-03`  
**Current Phase:** Phase 4 — Conflict Detection, Temporal Reasoning, Confidence Scoring & Decision Engine  
**Version:** `0.1.0`

MemoryMesh is an intelligent long-term memory management system for AI agents designed to extract structured facts, resolve entity identities, detect contradictions, reason over validity windows and contexts, compute explainable heuristic confidence breakdowns, apply safe decision workflows across Neo4j and ChromaDB, and maintain full version and audit history.

### Development Roadmap
- **Phase 1 — Environment Setup:** Monorepo scaffolding, validated `.env` configuration, structured JSON logging, health endpoints, Gemini SDK connectivity, Neo4j driver connectivity, ChromaDB persistent storage, and System Status UI.
- **Phase 2 — Database Development:** Authoritative Neo4j knowledge graph schema, Pydantic validation, deterministic entity/context normalization, source provenance registry, temporal `SUPERSEDES` versioning, manual contradictions, `DEPENDS_ON` graph traversal, audit logging (`MemoryEvent`), interactive `@xyflow/react` Memory Graph, Memory Explorer, Timeline, Conflict Center, and synthetic dataset seeder.
- **Phase 3 / 3.1 — AI Extraction, Semantic Matching & Stabilization:** Gemini-powered structured multi-fact & relationship extraction, property normalization, context & precision-preserving temporal extraction, entity resolution, CPU-based `all-MiniLM-L6-v2` embeddings, ChromaDB vector synchronization, prompt-injection hardening, and read-only extraction preview.
- **Phase 4 — Conflict Detection, Temporal Reasoning, Confidence Scoring & Decision Engine (Current):** Context/temporal/duplicate/contradiction/provenance/confidence/dependency engines, 8 intelligent operations (`ADD`, `UPDATE`, `MERGE`, `COEXIST`, `REPLACE`, `REJECT`, `DISPUTE`, `FLAG`), persisted `:MemoryDecision` graph nodes, server-side authority and confirmation guards, interactive Conflict Center resolution workflows, and evaluation benchmark (`evaluate_phase4.py`).
- **Phase 5 — Context-Aware Retrieval and Ask MemoryMesh:** Planned.
- **Phase 6 — Frontend Completion and Optimization:** Planned.
- **Phase 7 — Integration Testing and Performance Evaluation:** Planned.
- **Phase 8 — Deployment and Demonstration:** Planned.

> **Scope Note (Phase 4):** Interactive natural-language QA (`Ask MemoryMesh`) remains reserved for **Phase 5**. Phase 4 executes confirmation-gated memory operations (`apply_decision=true` or `/api/decisions/{id}/apply`) and never runs destructive `REPLACE` automatically without explicit `confirm_replace=true` and verified source authority.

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
| Package | Verified Version | Purpose |
| --- | --- | --- |
| `react` / `react-dom` | `19.3.1` | UI runtime |
| `vite` | `6.4.6` | Frontend build tool & dev server |
| `tailwindcss` / `@tailwindcss/vite` | `4.3.5` | Dark navy & charcoal utility-first styling |
| `react-router-dom` | `7.18.7` | Client-side routing across all 9 sidebar pages |
| `axios` | `1.21.1` | HTTP API client |
| `lucide-react` | `0.475.0` | Icon library |
| `@xyflow/react` | `13.0.3` | Interactive React Flow knowledge graph viewer |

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
│   │   └── reconcile_vector_index.py   # Inspect Neo4j ↔ ChromaDB sync state
│   ├── utils/                          # Structured logger, exception handlers, status helpers
│   └── tests/                          # Unit, integration, schema & Recall@5 evaluation tests
├── frontend/
│   ├── public/favicon.svg
│   ├── .env.example
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── components/                 # BrandLogo, Sidebar, StatusBadge, MemoryStatusBadge, RelatedMemoryComparison, ServiceCard, MetricCard, PageHeader
│       ├── layouts/AppLayout.jsx       # Responsive sidebar + main shell
│       ├── hooks/useSystemStatus.js    # Connectivity, index status & dashboard hook
│       ├── services/                   # apiClient.js, statusService.js, memoryService.js
│       ├── utils/                      # formatters.js, navigation.js
│       └── pages/                      # Dashboard, AddMemory (AI + Manual), MemoryExplorer (Keyword + Semantic), MemoryGraph, ConflictCenter, MemoryTimeline, SystemStatus, Settings, Placeholder
├── data/
│   └── sample_memories.json            # 30 graph records + 32 Phase 3 NL test scenarios
├── docs/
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

## 6. Running the Application (PowerShell)

```powershell
# Terminal 1 — FastAPI Backend (from repo root d:\spectov)
.\backend\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — React + Vite Frontend
npm.cmd --prefix frontend run dev
```

- Frontend: `http://localhost:5173`
- Backend Swagger Docs: `http://127.0.0.1:8000/docs`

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

### Phase 4 CLI Evaluation & Benchmark Commands
```powershell
cd d:\spectov
.\backend\.venv\Scripts\python.exe -m backend.scripts.evaluate_phase4
.\backend\.venv\Scripts\python.exe -m backend.scripts.evaluate_pending_memories --limit 50
```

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

---

## 8. Testing & Verification

```powershell
cd d:\spectov
.\backend\.venv\Scripts\pytest.exe -c backend\pytest.ini backend\tests -v
```

Frontend production build check:
```powershell
cd d:\spectov\frontend
npm.cmd run build
```

---

## 9. Known Limitations & Next-Phase Prerequisites
- **Phase 3.1 Scope Boundaries:** Gemini extraction requires a valid `GEMINI_API_KEY` in `backend/.env` (when absent or throttled, Manual Structured Entry on `/add-memory` remains operational). No automatic contradiction verdict (`ADD` / `UPDATE` / `MERGE` / `REPLACE` / `REJECT` / `COEXIST`), confidence score calculation, or automated historical superseding is executed in Phase 3.1.
- **Phase 4 / Phase 5 Prerequisites:** Phase 4 will consume confirmed `pending_review` / `scheduled` / `disputed` records, canonical properties/values, provenance metadata, temporal intervals, and semantic match candidates; Phase 5 (`Ask MemoryMesh`) will build context-aware retrieval QA atop the stabilized graph and vector stores.
