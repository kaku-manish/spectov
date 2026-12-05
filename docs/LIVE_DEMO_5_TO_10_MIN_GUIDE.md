# MemoryMesh (`SNH-AI-03`) — Complete 5–10 Minute Live Demonstration & Explanation Guide

**Workspace URL:** `http://localhost:5173`  
**Recommended Format:** 8 minutes live demo + 2 minutes Judge Q&A (compact 5-minute pacing also included below)  
**Target Rubric (`SNH '26`):** Technical Implementation (`25%`) · Innovation & Originality (`20%`) · Problem Solving & Impact (`20%`) · User Experience (`15%`) · Scalability & Feasibility (`10%`) · Presentation & Demo (`10%`)

---

## 1. Two-Minute Pre-Demo Checklist (Do This Before Judges Arrive)

1. **Check Neo4j AuraDB (`a8592f19`):** Open https://console.neo4j.io/ — AuraDB Free pauses automatically after inactivity (and occasionally resets routing tables when idle). If status says **`PAUSED`**, click **`...` → Resume** and wait until **`● RUNNING`**.
2. **Start / Verify Local Servers:**
   ```powershell
   cd d:\spectov
   .\scripts\start.ps1
   .\scripts\health-check.ps1
   ```
   Confirm `Backend: OK`, `gemini: Connected`, `chromadb: Connected`, `embeddings: Connected`, `Frontend: OK (HTTP 200 at http://localhost:5173)`.
   *(If `PID` ports were previously started manually, stop them first or open `http://localhost:5173` directly if already responding.)*
3. **Open 4 Clean Browser Tabs Ready:**
   - Tab 1: `http://localhost:5173/` (**Dashboard**)
   - Tab 2: `http://localhost:5173/demo` (**Live Demo Lab** — click **Reset Demo Session** so it starts fresh at `0` steps!)
   - Tab 3: `http://localhost:5173/graph` (**Memory Graph** — if AuraDB is `RUNNING`)
   - Tab 4: `http://localhost:5173/evaluation` (**Benchmarks & Comparison**)
4. **Stage Fail-Safe Rule:** Keep your main interactive flow on `/demo` and `/evaluation` first! `/demo` runs the full Gemini + reasoning + hybrid retrieval pipeline inside an isolated per-session `InMemoryGraphState` + temp ChromaDB directory, so even flaky venue Wi-Fi cannot break your live demo.

---

## 2. Minute-by-Minute Live Demonstration Script (`10 Minutes`)

> **Timing Tip for 5-Minute Slot:** If judges cut your slot to **5 minutes**, follow **Parts A → C (Steps 1, 3, 4, 6, 7 + Cold Vault) → E (`/evaluation`)** and skip Parts B and D.

---

### `[00:00 – 01:00]` Part A — The Problem Hook & Workspace Overview (`/` Dashboard)
- **What to Show:** Open **Dashboard** (`http://localhost:5173/`). Briefly scroll over the top Service Connectivity panel, Memory Lifecycle distribution, Phase 4 `8`-operation breakdown, and Phase 5 QA metrics.
- **What to Explain (Speak):**
  > "Standard AI agents store long-term memory in a flat vector database. When facts evolve over time—say `Server A` upgrades from `Python 3.10` to `3.12`—or when a rumor on Slack contradicts an official deployment log, or when `development` differs from `production`, similarity search retrieves conflicting snippets together and hallucinates wrong answers.
  > **MemoryMesh** replaces flat chunk storage with a **conflict-aware, temporally versioned Neo4j knowledge graph** paired with a **derived ChromaDB semantic index**, gated by an explainable **8-operation reasoning engine** and strictly read-only, citation-verified QA."

---

### `[01:00 – 01:45]` Part B — Architecture Verification & Safety (`/status` → `/settings`)
- **What to Click:** Open **System → System Status** (`/status`), then click **Settings** (`/settings`) in the contextual top bar.
- **What to Explain (Speak):**
  > "All 5 components run live: FastAPI backend, Google Gemini (`gemini-3.5-flash-lite`) for structured extraction and grounded synthesis, Neo4j for authoritative graph state, ChromaDB for 384-dimensional cosine retrieval using local CPU `all-MiniLM-L6-v2` embeddings, and zero leaked secrets on Settings. Notice `General Fallback: Strictly Off`—our assistant will never guess from parametric LLM memory if verified evidence is missing."

---

### `[01:45 – 05:30]` Part C — Live Guided Reasoning & Temporal QA (`/demo` Live Demo Lab)
- **What to Click:** Switch to `http://localhost:5173/demo`. Point to the green badge **`Isolated Session: DEMO-...`**.

1. **Step 1 — Baseline Creation (`ADD`):**
   - Click **Analyze Step** on Step 1 (`"Server Demo uses Python 3.10 in production."`, `2026-01-01`).
   - Show the **Stage 2 Reasoning Preview** card (`ADD` recommendation, confidence breakdown) → click **Confirm & Apply**.
   - *Explain:* `"Notice extraction is read-only first—nothing hits storage until explicit user/policy confirmation."`
2. **Step 2 — Semantic Duplicate & Independent Corroboration (`MERGE`):**
   - Run Step 2 (`"Server Demo runs version 3.10 of Python in the production environment."` from `Official CMDB`) → **Confirm & Apply**.
   - *Explain:* `"Even though phrasing changed, MemoryMesh normalizes the property to python_version, detects a semantic duplicate from an independent source, and executes MERGE—boosting confidence instead of cluttering the graph with duplicate facts."`
3. **Step 3 — Verified Temporal Upgrade (`UPDATE` & `SUPERSEDES`):**
   - Run Step 3 (`"Server Demo migrated from Python 3.10 to Python 3.12 on June 1, 2026."`) → **Confirm & Apply**.
   - Click the **Timeline** tab on the right panel.
   - *Explain:* `"MemoryMesh closes Python 3.10 as historical with valid_until = 2026-06-01, promotes 3.12 to current, and links them with a SUPERSEDES edge—preserving full audit history instead of overwriting."`
4. **Step 4 — Contradiction & Conservative Ambiguity Protection (`FLAG` / `DISPUTE`):**
   - Run Step 4 (`"Server Demo currently uses Python 3.11 in production."` from `Monitoring Telemetry API`) → **Confirm & Apply**.
   - Click the **Decisions & Conflicts** tab.
   - *Explain (Key Innovation Point!):* `"Look closely at what our safety policy does here: when a claim has explicit overlapping dates, MemoryMesh registers DISPUTE; when Gemini sees vague phrasing like 'currently' without an exact effective date (temporal_precision = unknown), Step 3 conservatively FLAGs it as pending_review with contradiction flagged. In BOTH paths, authoritative Python 3.12 is never silently overwritten."`
5. **Step 5 — Context Isolation (`COEXIST`):**
   - Run Step 5 (`"Server Demo uses Python 3.11 in development."`) → **Confirm & Apply**. Click back to **Live Graph**.
   - *Explain:* `"Development Python 3.11 does not contradict Production 3.12—MemoryMesh marks COEXIST scoped by explicit context nodes."`
6. **Steps 6, 7 & 8 — Point-in-Time & Context-Scoped Grounded QA (`Ask Step`):**
   - Click **Ask Step** on **Step 6** (*currently in production?*): point out it answers **`3.12`**, excludes historical `3.10`, and discloses the contested `3.11` claim with exact `[M...]` citations.
   - Click **Ask Step** on **Step 7** (*use in February 2026?*): point out it reconstructs `[2026-01-01, 2026-06-01)` and accurately answers **`Python 3.10`**.
   - Click **Ask Step** on **Step 8** (*use in development?*): returns **`Python 3.11`** cleanly with zero production leak.

---

### `[05:30 – 07:00]` Part D — Live Unseen Challenge (`Custom Sandbox Input` on `/demo`)
*This proves to judges that zero responses are hardcoded.*

1. **Challenge 1 — Low-Authority Source Protection (`REJECT`):**
   - In **Custom Sandbox Input** (bottom-left), keep **Add Fact** selected, select source **`Unverified Slack Chat`** (`reliability 0.35`), enter:
     ```text
     Server Demo uses Python 2.7 in production.
     ```
   - Click **Run** → show **`REJECT`** recommendation protecting authoritative `3.12`. Click **Confirm & Apply**.
2. **Challenge 2 — Brand-New Unseen Multi-Domain Entity:**
   - Select source **`Official CMDB`** (`reliability 0.95`), enter:
     ```text
     Cold Vault Zurich uses target_temperature -20C in warehouse.
     ```
   - Click **Run** → **Confirm & Apply**.
   - Toggle **Ask Sandbox**, ask:
     ```text
     What target_temperature does Cold Vault Zurich use in warehouse?
     ```
   - Click **Run** → show grounded cited answer **`-20C`** extracted, indexed, and cited live in seconds.

*(Optional 30s Add-On if AuraDB `RUNNING` cleanly: switch to Tab 3 `/graph`, click **Server A** or show `DEPENDS_ON` relationships between `Project Atlas → Application X → Server A / Postgres Primary` to highlight dependency impact analysis!)*

---

### `[07:00 – 08:30]` Part E — Quantitative Proof vs. Baseline RAG (`/evaluation`)
- **What to Show:** Switch to `http://localhost:5173/evaluation`.
- **Key Numbers to Call Out:**
  - *"We evaluated MemoryMesh on frozen disjoint 60/20/20 splits—220 ingestion/decision scenarios and 120 retrieval QA queries across 350 multi-era memories."*
  - **Headline Chart (MemoryMesh Electric Lime `#D5F24B` vs. Baseline Vector RAG Royal Indigo `#625BF6`):**
    - Deterministic QA accuracy: **`100.0%` vs `5.83%`** (**`+94.17 percentage points`**), with **`0.0%` unsafe authoritative citations** vs **`90.09%`** in standard vector RAG.
    - Bounded live `gemini-3.5-flash-lite` held-out QA (`N=10`): **`100.0%` (`10/10`) vs `10.0%` (`1/10`)**, plus **`100.0%` safe abstention**.
  - **6-Step Ablation Chart:** Vector-only similarity achieves just **`9.17%`**, rising to **`25.83%`** with temporal filtering, and **`100.0%`** only with full graph + eligibility + multi-signal ranking.
  - **8×8 Decision Matrix & Latency:** **`100.0%` held-out (`44/44`) decision accuracy**, **`F1 = 1.000`** contradiction detection, **`114.78 ms` retrieval P95 at `2,500` records**, and **`12/12` adversarial security vectors passed** (prompt injection, delimiter breakout, Cypher injection, secret redaction).
  - Mention the **JSON / CSV / Markdown** export buttons and click **Reset Demo Session** on `/demo` if leaving the booth ready for the next judge.

---

## 3. Judge Q&A Cheat Sheet (`[08:30 – 10:00]`)

1. **Q: Why use Neo4j + ChromaDB instead of just ChromaDB with metadata filters?**
   - **A:** Metadata filters can't traverse `SUPERSEDES` version chains, separate competing `CONTRADICTS` claims without mutating truth, verify multi-source `SUPPORTS` provenance without repeat-inflation, or run BFS `DEPENDS_ON` impact analysis (`Project Atlas → Application X → Server A`). In MemoryMesh, Neo4j is authoritative and ChromaDB can be reconciled/rebuilt (`reconcile_vector_index.py`) from the graph at any time.
2. **Q: What happens if a user tries prompt injection through chat or an ingested note?**
   - **A:** Every user statement is wrapped inside `<USER_STATEMENT_DATA>` delimiters; forbidden keys (`verified`, `confidence`, `source_verified`) returned in JSON are stripped server-side (`SEC-02`); `Ask MemoryMesh` QA has zero database write paths (`0` mutations enforced in architecture and tested across `12/12` security vectors).
3. **Q: Why did Step 4 return `FLAG` instead of `DISPUTE` in live Gemini mode?**
   - **A:** Because Gemini faithfully parsed `"currently"` with `temporal_precision = "unknown"` and `valid_from = null`. Decision Engine Step 3 (`STEP3_AMBIGUOUS_TEMPORAL_DATE`) refuses to auto-commit a dispute or overwrite without a concrete effective date—preserving active `3.12` while flagging `3.11` for review. Concrete overlapping dates deterministically produce `DISPUTE` (covered by `test_phase8_task2_flag_vs_dispute.py`).
4. **Q: What if Gemini or Neo4j goes down during production or a demo?**
   - **A:** `Neo4jDatabase` sanitizes credentials/hostnames in `503` responses (`***:7687`), ChromaDB sync failures never abort Neo4j truth (`vector_status = index_failed` is retryable via `backfill_embeddings`), and Gemini outages trigger bounded exponential retries or read-only deterministic grounded synthesis.
5. **Q: What are the current honest limitations you identified?**
   - **A:** Sync CPU embeddings (`all-MiniLM-L6-v2`) serialize above `10` concurrent threads (`15.60` peak RPS); compact models (`gemini-3.5-flash-lite`) occasionally leave `valid_from` null on phrases like `"starting July 15, 2026"` (`40%` exact schema / `80%` entity-prop-val on live extraction sample, handled via citation validators/fallbacks); `11/220` CMDB corrections labeled subtype `SOURCE_DISAGREEMENT` while still picking `REPLACE`; and the prototype runs in loopback single-user scope without JWT/RBAC or Docker runtime tested locally.
