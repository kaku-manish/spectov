# MemoryMesh — Phase 6 Live Demo Lab Guide

**Problem Statement ID:** `SNH-AI-03`  
**Route:** `/demo` (`LiveDemoPage.jsx`)  
**Backend Namespace Controller:** `backend/services/demo_service.py` & `backend/routes/demo.py`

---

## 1. Strict Sandbox Isolation Architecture

The Live Demo Lab (`POST /api/demo/sessions`) runs against a dedicated, isolated runtime namespace per browser session (`DEMO-...`) so live demonstrations never mutate or contaminate production/development data:

- **Graph Isolation:** Uses an isolated per-session `InMemoryGraphState` paired with `FakeEntityRepository`, `FakeSourceRepository`, `FakeMemoryRepository`, `FakeConflictRepository`, `FakeDecisionRepository`, and `FakeGraphRepository`. Primary Neo4j records remain untouched.
- **Vector Isolation:** Provisions a dedicated temporary ChromaDB persistent directory (`tempfile.TemporaryDirectory(prefix="memorymesh_demo_...")`) per session rather than touching `backend/storage/chroma`.
- **Full Real Pipeline:** Executes the authentic `MemoryAnalysisService`, `ReasoningService`, `ResolutionService`, `RetrievalService`, and `AnswerGenerationService` (with `gemini-3.5-flash-lite` extraction + synthesis when Gemini is reachable, and transparent deterministic fallback only if Gemini is unavailable). Zero outcomes are hardcoded or overridden.
- **Session-Scoped Reset:** Clicking **Reset Demo Session** invokes `POST /api/demo/sessions/{session_id}/reset`, clearing ONLY that demo session back to `0` memories and its `4` synthetic demo sources while keeping primary stores and any other sessions intact.

### Pre-Seeded Synthetic Demo Sources
1. `DEMO-SRC-DEPLOY` — **CI/CD Deployment Pipeline** (`Deployment log`, Verified, policy `0.95`)
2. `DEMO-SRC-CMDB` — **Official CMDB** (`Official database`, Verified, policy `0.95`)
3. `DEMO-SRC-MONITOR` — **Monitoring Telemetry API** (`Verified API`, Verified, policy `0.90`)
4. `DEMO-SRC-UNVERIFIED` — **Unverified Slack Chat** (`Unverified source`, Unverified, policy `0.35`, usable via **Custom Sandbox Input** to demonstrate low-authority `REJECT` decisions)

---

## 2. Guided 8-Step Walkthrough

Execute Steps 1–8 sequentially in the left panel; watch **Stage 2 Reasoning Preview**, **Live Graph**, **Timeline**, **Decisions & Conflicts**, and **Grounded Answer Output** update reactively in real time:

1. **Step 1 — Add Initial Memory** (`Analyze Step` -> `Confirm & Apply`)
   - *Claim:* `"Server Demo uses Python 3.10 in production."` (Source: `DEMO-SRC-DEPLOY`, `2026-01-01`)
   - *Demonstrates:* Baseline entity/fact creation (`ADD`).
2. **Step 2 — Introduce Duplicate Information** (`Analyze Step` -> `Confirm & Apply`)
   - *Claim:* `"Server Demo runs version 3.10 of Python in the production environment."` (Source: `DEMO-SRC-CMDB`)
   - *Demonstrates:* Property normalization + semantic matching + independent corroboration (`MERGE`) without duplicate active nodes.
3. **Step 3 — Introduce Temporal Update** (`Analyze Step` -> `Confirm & Apply`)
   - *Claim:* `"Server Demo migrated from Python 3.10 to Python 3.12 on June 1, 2026."` (Source: `DEMO-SRC-DEPLOY`)
   - *Demonstrates:* Version evolution (`UPDATE`): closes Python `3.10` as `historical` (`valid_until=2026-06-01`) and activates Python `3.12` linked by `SUPERSEDES`.
4. **Step 4 — Introduce Contradictory Information** (`Analyze Step` -> `Confirm & Apply`)
   - *Claim:* `"Server Demo currently uses Python 3.11 in production."` (Source: `DEMO-SRC-MONITOR`)
   - *Demonstrates:* Real Phase 4 contradiction analysis against `3.12`: deterministic temporal extraction (`temporal_precision="none"`) yields `DISPUTE` (`TEMPORAL_OVERLAP` Conflict node), while live Gemini (`gemini-3.5-flash-lite`) extracting `"currently"` with `temporal_precision="unknown"` & `valid_from=null` triggers Step 3 (`STEP3_AMBIGUOUS_TEMPORAL_DATE`) to conservatively `FLAG` (`pending_review`, `contradicts=True`) — in both cases preserving active `Python 3.12` intact (`0` silent overwrites).
5. **Step 5 — Introduce Context Difference** (`Analyze Step` -> `Confirm & Apply`)
   - *Claim:* `"Server Demo uses Python 3.11 in development."` (`environment=development`, Source: `DEMO-SRC-DEPLOY`)
   - *Demonstrates:* Context-scoped separation (`COEXIST`) alongside production `3.12`.
6. **Step 6 — Ask Current Question** (`Ask Step`)
   - *Question:* `"Which Python version does Server Demo currently use in production?"`
   - *Demonstrates:* Grounded hybrid retrieval citing `3.12` while transparently disclosing the open `3.11` conflict and excluding superseded `3.10`.
7. **Step 7 — Ask Historical Question** (`Ask Step`)
   - *Question:* `"Which Python version did Server Demo use in February 2026?"`
   - *Demonstrates:* Point-in-time reconstruction over `[valid_from, valid_until)` bounds returning `Python 3.10`.
8. **Step 8 — Ask Context-Specific Question** (`Ask Step`)
   - *Question:* `"Which Python version does Server Demo use in development?"`
   - *Demonstrates:* Context filtering returning `Python 3.11` without production contamination.

---

## 3. Custom Interactive Sandbox & Cleanup

- Switch the **Custom Sandbox Input** widget between **Add Fact** (choose any synthetic demo source and enter free-form text) and **Ask Sandbox** to test novel queries or low-authority unverified claims (`DEMO-SRC-UNVERIFIED` -> `REJECT`).
- Click **Reset Demo Session** -> **Reset Demo Sandbox** at any time to restart cleanly for the next evaluator.
