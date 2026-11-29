# AMS Knowledge Platform

Zero-cost (`$0`) local knowledge base, hybrid search engine, and ticket triage service for **Adobe Experience Manager (AEM) / Adobe Managed Services (AMS)** incidents. Runs 100% on local CPU and exposes a REST API (`127.0.0.1:8000`), an MCP server (`app/mcp_server.py`), a CLI helper (`scripts/ams_client.py`), and a React Web UI (`web/`).

## Architecture

```text
knowledge/tickets.jsonl + knowledge/categories.yaml
      └─ ingestion/ingest.py ─┬─ data/ams_kb.db (SQLite + FTS5 porter unicode61)
                              └─ data/embeddings.npy + ids.json + meta.json

Shared Core Services (app/services/)
  ├─ SearchService   : AEM Synonyms + BM25 top-30 (max_tokens=64) ∥ Cosine top-30 → RRF (k=60)
  └─ ClassifyService : Top-3-per-category capped k-NN + class-imbalance weighting
                        + keyword boost + Signal Strength Gate (γ)
                        + multi-label detection + duplicate check (cosine >= 0.90)
        ├──▶ FastAPI REST API (app/main.py) ──▶ React Web UI (web/) / scripts/ams_client.py
        └──▶ MCPServer (app/mcp_server.py)  ──▶ IDE / Coding Agents (stdio / sse / streamable-http)
```

### Core Capabilities
- **Symptom-Only Indexing:** Only `title + description` are indexed in FTS5 and embedded in `embeddings.npy`. `root_cause` and `resolution` are stored separately and returned post-match.
- **Long-Description Support:** `FastEmbedService` automatically splits long descriptions (`> 260` words) into overlapping chunks prefixed with the ticket title, computes mean-pooled L2-normalized vectors, and passes up to `64` unique tokens to FTS5 BM25.
- **Imbalance & Multi-Label Handling:** Caps k-NN votes to the top 3 neighbors per category with inverse-frequency balancing, and populates `predicted_categories` + `is_multi_label` when an incident spans multiple subsystems.
- **Anti-Forced-Classification:** Signal Strength Gate ($\gamma$) scales confidence down on weak or out-of-domain inputs and routes them to `requires_human_review = true`.

---

## Quick Start (Windows PowerShell)

### 1. Create Environment & Install Dependencies
```powershell
uv venv --python 3.11 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
```

### 2. Ingest Knowledge Base
Reads `knowledge/tickets.jsonl` (falling back to `knowledge/tickets.sample.jsonl` if absent):
```powershell
.venv\Scripts\python.exe -m ingestion.ingest
```

### 3. Run Local API Server & Web UI
```powershell
# Terminal 1: FastAPI REST API (Swagger UI at http://127.0.0.1:8000/docs)
.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000

# Terminal 2: React 19 + Tailwind CSS v4 Web UI (http://localhost:5173)
cd web
npm.cmd install
npm.cmd run dev
```

### 4. Query via CLI Helper
```powershell
.venv\Scripts\python.exe scripts/ams_client.py health

.venv\Scripts\python.exe scripts/ams_client.py classify `
  --title "Stale HTML served on public site after publish" `
  --description "Authors activated /content/brand/us/en/home and Publish 4503 updated, but public domain shows old banner"

.venv\Scripts\python.exe scripts/ams_client.py search `
  -q "visitors see old banner after publish" `
  -q "dispatcher statfileslevel invalidate html" `
  --limit 5
```

### 5. Run MCP Server (Optional)
```powershell
.venv\Scripts\python.exe -m app.mcp_server --transport stdio
```

---

## Evaluation & Tests

```powershell
# Unit & integration tests (REST API, MCP, Search, Classify, Ingest, Long Descriptions)
.venv\Scripts\pytest.exe -v

# Quantitative Search (Recall@5, MRR@5) & Stratified 80/20 Classification benchmark
.venv\Scripts\python.exe -m eval.eval

# Frontend production build check
cd web; npm.cmd run build
```

---

## Using Production Ticket Exports

1. Update `knowledge/categories.yaml` via PR.
2. Export preprocessed English tickets into `knowledge/tickets.jsonl` (gitignored by default):
   ```json
   {"ticket_id":"AMS-1024","type":"bug","title":"...","description":"...","category":"caching","subcategory":"dispatcher-cache","root_cause":"...","resolution":"...","created":"2026-03-01"}
   ```
3. Re-run `.venv\Scripts\python.exe -m ingestion.ingest` and `.venv\Scripts\python.exe -m eval.eval`.

---

## Development Notes

- **Port 8000 Conflict:** If another process occupies port `8000`, launch Uvicorn on another port (e.g. `--port 8015`), set `$env:AMS_API_URL="http://127.0.0.1:8015"` for `scripts/ams_client.py`, and enter `http://127.0.0.1:8015` in the Web UI header input.
- **Windows PowerShell & npm:** Use `npm.cmd` / `npx.cmd` instead of `npm` / `npx` if PowerShell execution policy blocks `.ps1` scripts.
- **Offline Model Cache:** Pre-download the `BAAI/bge-small-en-v1.5` cache directory and set `$env:AMS_EMBEDDING_CACHE_DIR` (or pass `--cache-dir` to `ingestion.ingest`) on restricted networks.
- **Reloading After Re-Ingest:** `VectorRepository` and `CategoryRepository` load indexes into RAM at startup. Restart Uvicorn and any running MCP server process after re-running `ingestion.ingest` or editing `categories.yaml`.
- **Environment Overrides:** Classification thresholds can be tuned without code changes via `AMS_CONFIDENCE_THRESHOLD`, `AMS_MARGIN_THRESHOLD`, `AMS_WEAK_SIGNAL_FLOOR`, `AMS_STRONG_SIGNAL_COSINE`, and `AMS_DUPLICATE_THRESHOLD`.

---

## Agent Skills (`skills/`)

- [ams-rca-finding/SKILL.md](file:///c:/Users/huunh/Downloads/ticket-triagle/skills/ams-rca-finding/SKILL.md)
- [ticket-classification/SKILL.md](file:///c:/Users/huunh/Downloads/ticket-triagle/skills/ticket-classification/SKILL.md)
- [historical-ticket-search/SKILL.md](file:///c:/Users/huunh/Downloads/ticket-triagle/skills/historical-ticket-search/SKILL.md)
