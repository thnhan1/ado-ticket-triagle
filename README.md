# AMS Knowledge Platform (Local MVP)

Zero-cost (`$0`) local knowledge base, hybrid search engine, and ticket triage service for **Adobe Experience Manager (AEM) / Adobe Managed Services (AMS)** incidents. Designed to be queried by **GitHub Copilot, Antigravity, or Claude Code Skills** over localhost REST (`http://127.0.0.1:8000`).

## Architecture

```text
knowledge/tickets.jsonl + knowledge/categories.yaml
      └─ ingestion/ingest.py ─┬─ data/ams_kb.db (SQLite + FTS5 porter unicode61)
                              └─ data/embeddings.npy + ids.json + meta.json
app/main.py (FastAPI)
  ├─ search_service   : AEM Synonyms + BM25 top-30 ∥ Cosine top-30 → RRF (k=60)
  └─ classify_service : Hybrid top-10 weighted vote + keyword boost
                        + Signal Strength Gate (anti-forced-classification)
                        + Semantic duplicate detection (cosine >= 0.90)
skills/* + scripts/ams_client.py ──> REST API (127.0.0.1:8000)
```

### Key Design Principles
- **Symptom-Only Indexing:** Only `title + description` are indexed in FTS5 and embedded in `.npy`. `root_cause` and `resolution` are never indexed, ensuring incoming bug symptoms match historical symptoms accurately.
- **Anti-Forced-Classification:** Inspired by Augment Code's *AI Ticket Triage* guidelines, relative vote shares are gated by absolute domain similarity and keyword matches (`gamma`), preventing unrelated or novel inputs from receiving artificially high confidence.
- **Zero Cloud Cost:** Runs 100% locally on CPU via `fastembed` (`BAAI/bge-small-en-v1.5` ONNX) and SQLite FTS5.

---

## Quick Start (Windows PowerShell)

### 1. Create Environment & Install Dependencies
```powershell
uv venv --python 3.11 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
```
*(Or with standard Python 3.11/3.12 `pip`: `python -m venv .venv && .venv\Scripts\pip install -r requirements.txt`)*

### 2. Ingest Knowledge Base
By default, `ingest.py` reads `knowledge/tickets.jsonl` (falling back to `knowledge/tickets.sample.jsonl` if absent):
```powershell
.venv\Scripts\python.exe -m ingestion.ingest
```

> **Offline / Air-gapped Machines:** Pre-download the fastembed cache folder and set `$env:AMS_EMBEDDING_CACHE_DIR="C:\path\to\cache"` (or pass `--cache-dir`).

### 3. Run Local API Server
```powershell
.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```
- Interactive Swagger UI: `http://127.0.0.1:8000/docs`

### 4. Query via CLI Helper or `curl.exe`
```powershell
# Health check
.venv\Scripts\python.exe scripts/ams_client.py health

# Classify an incoming ticket
.venv\Scripts\python.exe scripts/ams_client.py classify `
  --title "Stale HTML served on public site after publish" `
  --description "Authors activated /content/brand/us/en/home and Publish 4503 updated, but public domain shows old banner"

# Multi-query hybrid search
.venv\Scripts\python.exe scripts/ams_client.py search `
  -q "visitors see old banner after publish" `
  -q "dispatcher statfileslevel invalidate html" `
  --limit 5
```

---

## Evaluation & Tests

Run unit and API integration tests:
```powershell
.venv\Scripts\pytest.exe -v
```

Run the quantitative Search (Recall@5, MRR@5) and Stratified 80/20 Classification benchmark:
```powershell
.venv\Scripts\python.exe -m eval.eval
```

---

## Bringing Your Own Production Tickets

1. Review and customize `knowledge/categories.yaml` via PR.
2. Export preprocessed English tickets into `knowledge/tickets.jsonl` (gitignored by default so sensitive data is never committed). Each line must follow:
   ```json
   {"ticket_id":"AMS-1024","type":"bug","title":"...","description":"...","category":"caching","subcategory":"dispatcher-cache","root_cause":"...","resolution":"...","created":"2026-03-01"}
   ```
3. Re-run `.venv\Scripts\python.exe -m ingestion.ingest` and `.venv\Scripts\python.exe -m eval.eval`.

---

## Included Agent Skills (`skills/`)

- `skills/ams-rca-finding/SKILL.md`: Full triage -> multi-query search -> RCA hypothesis -> source-code verification workflow.
- `skills/ticket-classification/SKILL.md`: Calibrated category routing, duplicate flagging, and human-in-the-loop escalation.
- `skills/historical-ticket-search/SKILL.md`: Multi-angle symptom query expansion and precedent lookup.
