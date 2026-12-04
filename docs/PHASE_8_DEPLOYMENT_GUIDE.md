# Phase 8 — Deployment, Local Fallback & Persistence Guide

**Project:** MemoryMesh — Conflict-Aware Long-Term AI Memory (`SNH-AI-03`)  
**Workspace:** `d:\spectov`  
**Target Milestone:** Phase 8 — Final Deployment & Hackathon Submission  

---

## 1. System Architecture

```mermaid
flowchart TD
    User["User / Browser (12 Routes)"] --> Frontend["React 19 + Vite UI / Nginx Proxy (:5173)"]
    Frontend -->|"/api/*"| FastAPI["FastAPI Backend (:8000)"]

    subgraph Engines["Deterministic + AI Memory Engines"]
        Extract["Extraction + Prompt-Injection Guards"]
        Norm["Entity, Property, Context & Temporal Normalization"]
        Reason["Contradiction, Duplicate, Provenance & 8-Class Decision Engine"]
        Retrieve["14-Intent Query Parser + Hybrid Graph/Vector Retrieval + Citation Validator"]
    end

    FastAPI --> Engines
    FastAPI -->|"gemini-3.5-flash-lite"| Gemini["Google Gemini API"]
    FastAPI -->|"all-MiniLM-L6-v2 (384-d CPU)"| Chroma["Persistent ChromaDB (storage/chroma)"]
    FastAPI -->|"Authoritative Graph (AuraDB or explicit local-neo4j)"| Neo4j["Neo4j Graph Database (:7687)"]
    FastAPI -->|"Per-session temp store + chroma namespace"| Demo["Isolated Live Demo Lab (/demo)"]
```

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI + Engines
    participant N as Neo4j / Isolated Graph
    participant C as ChromaDB Index
    U->>API: POST /api/memory/analyze (Natural-Language Claim)
    API-->>U: Read-Only Preview + Phase 4 Decision (ADD/UPDATE/MERGE/COEXIST/REPLACE/DISPUTE/FLAG/REJECT)
    U->>API: POST /api/memory/confirm (Explicit Confirmation + Idempotency Key)
    API->>N: Atomic Graph Update + MemoryDecision + MemoryEvent Audit Trail
    API->>C: Index Non-Archived Memory Vector (Exclude Archived)
    API-->>U: Confirmed State & Stored Memory IDs
    U->>API: POST /api/query (Ask MemoryMesh)
    API->>N: Graph Candidate + Historical/Context Filtering (Read-Only)
    API->>C: Semantic Candidate Lookup
    API-->>U: Strictly Cited Grounded Answer or Safe Abstention
```

---

## 2. One-Command Native Windows Startup (Verified Live)

All Windows control scripts live under [scripts/](file:///d:/spectov/scripts/start.ps1), bypass system HTTP proxies on loopback interfaces (`127.0.0.1`, `localhost`), preserve existing credentials in `.env`, and never reset or erase stored memories on startup:

```powershell
cd d:\spectov

# 1. First-time setup (creates .venv, installs Python/npm deps, copies *.example -> .env ONLY if absent)
.\scripts\setup.ps1

# 2. Launch FastAPI backend (:8000) + Vite frontend (:5173)
.\scripts\start.ps1

# 3. Verify live dependencies, evaluation cache, and frontend HTTP health
.\scripts\health-check.ps1

# 4. Launch isolated Live Demo Lab session (add -RunWalkthrough to execute all 8 guided steps via API)
.\scripts\start-demo.ps1 -RunWalkthrough

# 5. Stop ONLY the workspace FastAPI + Vite PIDs cleanly
.\scripts\stop.ps1
```

### Live Endpoints
- **Workspace UI:** `http://localhost:5173`
- **Live Demo Lab:** `http://localhost:5173/demo`
- **System Evaluation & Benchmarks:** `http://localhost:5173/evaluation`
- **FastAPI Interactive Swagger Docs:** `http://127.0.0.1:8000/docs`

---

## 3. Docker Deployment Configuration (Local-First)

Docker deployment manifests are complete and cleanly exclude secrets via [.dockerignore](file:///d:/spectov/.dockerignore), [backend/.dockerignore](file:///d:/spectov/backend/.dockerignore), and [frontend/.dockerignore](file:///d:/spectov/frontend/.dockerignore):

- [backend/Dockerfile](file:///d:/spectov/backend/Dockerfile) — Non-root Python `3.11-slim` image, persistent volumes for ChromaDB (`/app/backend/storage/chroma`) and HuggingFace cache (`/app/.cache/huggingface`), `/api/health` container healthcheck.
- [frontend/Dockerfile](file:///d:/spectov/frontend/Dockerfile) + [frontend/nginx.conf](file:///d:/spectov/frontend/nginx.conf) — Multi-stage Node `22-alpine` Vite bundle (`VITE_API_BASE_URL=""`) served behind Nginx reverse-proxying `/api/*` and `/docs` to `backend:8000`.
- [docker-compose.yml](file:///d:/spectov/docker-compose.yml) — Loopback-bound ports (`127.0.0.1:5173:80`, `127.0.0.1:8000:8000`), persistent named volumes (`chroma_data`, `hf_cache`, `neo4j_data`), and optional `local-neo4j` profile (`127.0.0.1:7687:7687`).

```powershell
# Default mode using credentials configured in backend/.env (e.g., AuraDB):
docker compose up -d --build

# Explicit local Neo4j Community Edition fallback mode (never overwrites backend/.env AuraDB settings):
$env:LOCAL_NEO4J_PASSWORD = "<SET_STRONG_LOCAL_PASSWORD>"
docker compose --profile local-neo4j up -d --build
```

> **Verification Honesty Note:** `docker` / `docker compose` CLI is **not installed** on the verification Windows host (`CommandNotFoundException`), so live `docker compose up -d --build` execution is **unverified locally** and documented as configuration-ready. Native Windows execution via `scripts/setup.ps1`, `scripts/start.ps1`, `scripts/health-check.ps1`, `scripts/start-demo.ps1`, and `scripts/stop.ps1` **is verified live**.

---

## 4. Explicit Local Neo4j Community Fallback (Never Silent)

When external Neo4j AuraDB (`a8592f19.databases.neo4j.io:7687`) is offline (`DNS NXDOMAIN`), MemoryMesh never silently alters `backend/.env` or fabricates persisted graph writes:

1. Inspect [backend/.env.local-neo4j.example](file:///d:/spectov/backend/.env.local-neo4j.example) (`NEO4J_URI=bolt://127.0.0.1:7687`, `NEO4J_DATABASE=neo4j`).
2. Start a local Neo4j `5.26-community` container (`docker compose --profile local-neo4j up -d`) or local Windows Neo4j server on `127.0.0.1:7687` with Java 17/21 LTS.
3. Explicitly copy/update `backend/.env` with your local Neo4j password, then initialize constraints and synthetic demo records:
```powershell
.\backend\.venv\Scripts\python.exe -m backend.scripts.initialize_database
.\backend\.venv\Scripts\python.exe -m backend.scripts.seed_database
.\backend\.venv\Scripts\python.exe -m backend.scripts.reconcile_vector_index
```
> **Cloud vs Local Sync Boundary:** Local synthetic data ([sample_memories.json](file:///d:/spectov/data/sample_memories.json) and [local_demo_backup.json](file:///d:/spectov/data/local_demo_backup.json)) is isolated from AuraDB until both instances are reachable and explicitly synchronized.

---

## 5. Authoritative Backup, Integrity Audit & Isolated Restore Testing

MemoryMesh provides [backup_restore.py](file:///d:/spectov/backend/scripts/backup_restore.py) for non-destructive snapshots, graph/vector verification, and isolated restore testing (refusing any restore path inside primary `CHROMA_PATH`):

```powershell
# 1. Verify offline synthetic dataset integrity + ChromaDB index parity
.\backend\.venv\Scripts\python.exe -m backend.scripts.backup_restore verify --offline-sample data/sample_memories.json

# 2. Export safe JSON backup (live Neo4j when reachable, or explicit synthetic fallback; zero credentials exported)
.\backend\.venv\Scripts\python.exe -m backend.scripts.backup_restore backup --output backups/memorymesh_snapshot.json --fallback-sample data/sample_memories.json

# 3. Verify restoration into an isolated temp directory (main DB never modified)
.\backend\.venv\Scripts\python.exe -m backend.scripts.backup_restore restore-isolated --input data/local_demo_backup.json --target-chroma-dir "$env:TEMP\mm_restore_verify"
```
