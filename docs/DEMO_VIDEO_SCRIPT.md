# MemoryMesh (`SNH-AI-03`) — Live Demo Video Walkthrough Script

**Target Duration:** ~4 minutes (`04:00`)  
**Workspace URL:** `http://localhost:5173` (launched via `.\scripts\start.ps1`)  
**Primary Demo Route:** `http://localhost:5173/demo` (Isolated Live Demo Lab — zero contamination of primary stores)

---

### `[00:00 – 00:35]` Problem Hook & Architecture Overview (`/status` & `/`)
- **Action:** Show `/status` briefly, then `/` Dashboard.
- **Narration:**
  > "Most AI agents store long-term memory in a flat vector database. When facts change over time, disagree across sources, or differ between `production` and `development`, vector RAG blends stale or contradictory chunks together.  
  > MemoryMesh solves this with an authoritative versioned knowledge graph synchronized to ChromaDB, gated by an explainable 8-operation reasoning engine."
- **Visual Check:** Point out live service indicators on `/status` (FastAPI Connected, Gemini `gemini-3.5-flash-lite` Connected, ChromaDB Connected, Embeddings `384-d` CPU Connected, plus honest sanitized status handling for external Neo4j availability).

---

### `[00:35 – 02:30]` Live Demo Lab: Guided 8-Step Lifecycle (`/demo`)
Open `http://localhost:5173/demo` (confirm fresh isolated session `DEMO-...`). Execute Steps 1–8 in sequence:

1. **Step 1 — Initial Fact (`ADD`):**
   - Claim: `"Server Demo uses Python 3.10 in production."` (`DEMO-SRC-DEPLOY`, `2026-01-01`).
   - Show: Read-only **Stage 2 Preview** (`ADD`), click **Confirm & Apply**, highlight new node in **Live Graph**.
2. **Step 2 — Duplicate Corroboration (`MERGE`):**
   - Claim: `"Server Demo runs version 3.10 of Python in the production environment."` (`DEMO-SRC-CMDB`).
   - Show: Corroboration merges into existing memory (`MERGE`) with `SUPPORTS` provenance and increased confidence instead of creating duplicate active records.
3. **Step 3 — Verified Temporal Migration (`UPDATE`):**
   - Claim: `"Server Demo migrated from Python 3.10 to Python 3.12 on June 1, 2026."` (`DEMO-SRC-DEPLOY`).
   - Show: Switch to **Timeline** tab: Python `3.10` transitions cleanly to `historical` (`valid_until=2026-06-01`) while `3.12` becomes `current`, joined by `SUPERSEDES`.
4. **Step 4 — Contradiction & Conservative Ambiguity Handling (`FLAG` / `DISPUTE`):**
   - Claim: `"Server Demo currently uses Python 3.11 in production."` (`DEMO-SRC-MONITOR`).
   - Narration:
     > "Notice our safety guard: with live Gemini extracting `'currently'` without an exact effective date (`temporal_precision='unknown'`), MemoryMesh triggers Step 3 (`STEP3_AMBIGUOUS_TEMPORAL_DATE`) and conservatively **FLAGs** the claim into `pending_review` (`contradicts=True`) — just as explicit overlapping dates trigger `DISPUTE`. Either way, authoritative `Python 3.12` is **never silently overwritten**."
5. **Step 5 — Multi-Environment Scoping (`COEXIST`):**
   - Claim: `"Server Demo uses Python 3.11 in development."` (`DEMO-SRC-DEPLOY`).
   - Show: `production=3.12` and `development=3.11` stay `current` side by side (`CONTEXT_DIFFERENCE`).
6. **Step 6 — Current Production QA (`Ask Step`):**
   - Question: `"Which Python version does Server Demo currently use in production?"`
   - Show: Cites authoritative `3.12`, excludes historical `3.10`, and transparently warns about open `3.11` review/conflict status.
7. **Step 7 — Point-in-Time Historical QA (`Ask Step`):**
   - Question: `"Which Python version did Server Demo use in February 2026?"`
   - Show: Reconstructs `[2026-01-01, 2026-06-01)` cleanly -> cites `Python 3.10`.
8. **Step 8 — Context-Scoped QA (`Ask Step`):**
   - Question: `"Which Python version does Server Demo use in development?"`
   - Show: Returns `Python 3.11` with zero production leak.

---

### `[02:30 – 03:15]` Unseen Custom Fact & Provenance Guard (`/demo` Custom Sandbox)
- **Action:** Switch **Custom Sandbox Input** to **Add Fact**:
  1. Select `DEMO-SRC-UNVERIFIED` (`Unverified Slack Chat`) and submit a conflicting claim (`"Server Demo uses Python 2.7 in production."`) -> highlight `REJECT` / low-authority protection keeping `3.12` untouched.
  2. Switch to a brand-new unseen multi-domain entity (`"Cold Vault Zurich runs at -20C in warehouse."` with `DEMO-SRC-CMDB` -> confirm -> switch to **Ask Sandbox**: `"What temperature does Cold Vault Zurich run at in the warehouse?"`) -> show `gemini_grounded` cited answer for `-20C`, proving zero hardcoded demo scripting.

---

### `[03:15 – 04:00]` Benchmarks, Exports & Clean Reset (`/evaluation`)
- **Action:** Navigate to `http://localhost:5173/evaluation`.
- **Narration & Visuals:**
  - Highlight Electric Lime (`#D5F24B`) MemoryMesh vs. Royal Indigo (`#625BF6`) Baseline Vector RAG and Burnt Orange (`#E76F51`) conflict/latency metrics:
    - **100.0% 8-Class Decision Accuracy (`held_out 44/44`)**, **1.000 Contradiction Binary F1 (`N=220`)**.
    - **MemoryMesh `100.0%` vs. Baseline Vector RAG `5.83%`** deterministic (`+94.17 pp`), and **`100.0%` (`10/10`) vs. `10.0%` (`1/10`)** in bounded live `gemini-3.5-flash-lite` runs (`100.0%` safe abstention).
    - `8x8` Decision Confusion Matrix, 6-Step Ablation (`9.17% -> 100.0%`), `2,500`-memory Scalability P95 (`114.78 ms`), and interactive `JSON` / `CSV` / `Markdown` benchmark export buttons.
  - Mention **Reset Demo Session** on `/demo` restores the sandbox cleanly to `0` memories in one click for the next judge.
