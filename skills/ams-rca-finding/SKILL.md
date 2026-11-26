---
name: ams-rca-finding
description: End-to-end Root Cause Analysis (RCA) workflow for incoming AEM / AMS tickets using the local AMS Knowledge Platform REST API. Use when investigating bugs, incidents, or production issues in AEM, Dispatcher, Oak, OSGi, DAM, or SSO.
---

# AMS Root Cause Analysis (RCA) Skill

Use the local **AMS Knowledge Platform** (`http://127.0.0.1:8000`) to triage incoming AEM/AMS tickets, retrieve similar historical incidents, formulate root-cause hypotheses, and verify them against the codebase.

> **CRITICAL RULE — HYPOTHESIS ONLY:**
> Results returned by `/api/v1/classify` and `/api/v1/search` are **historical suggestions only**, never ground truth. Always verify every suspected root cause against actual source code, OSGi configurations (`ui.config`), Dispatcher farm files (`dispatcher/src`), or Oak index definitions (`ui.apps`) before concluding or proposing a fix.

## Workflow

### Step 1: Verify Knowledge Base Availability
Check that the local service is online before running triage:

```bash
python scripts/ams_client.py health
# Or via curl.exe:
curl.exe -s http://127.0.0.1:8000/api/v1/health
```

If unreachable, start the service locally (`uvicorn app.main:app --host 127.0.0.1 --port 8000`).

### Step 2: Classify the Incoming Ticket
Call `/api/v1/classify` with the ticket's symptom `title` and `description`:

```bash
python scripts/ams_client.py classify \
  --title "<ticket title>" \
  --description "<symptom description, error logs, affected paths>"
```

Or with `curl.exe`:
```bash
curl.exe -s -X POST http://127.0.0.1:8000/api/v1/classify \
  -H "Content-Type: application/json" \
  -d "{\"title\":\"Stale HTML after publish\",\"description\":\"Authors published /content/site/en but visitors see yesterday's banner\"}"
```

Inspect the response fields:
- `potential_duplicate` / `duplicate_ticket_id`: If `true`, immediately inspect `duplicate_ticket_id` via `ticket` command to check if this exact issue was already solved.
- `requires_human_review` & `review_reasons`: If `true` (`low_confidence`, `narrow_margin`, or `weak_domain_signal`), do **not** trust the top category blindly — investigate both `category` and `alternatives[]`.
- `suggested_skill`: Note the recommended domain investigation area.

### Step 3: Multi-Query Historical Search (3–5 Query Variants)
Generate **3 to 5 distinct query variants** covering:
1. Original user symptom paraphrased concisely.
2. Specific exception classes, HTTP status codes, or JCR paths mentioned.
3. Equivalent AEM technical terminology (e.g., *stale page* -> *dispatcher statfileslevel invalidate*).

Run all variants in one command (automatically deduplicates and ranks hits across variants):

```bash
python scripts/ams_client.py search \
  -q "visitors see outdated HTML after page activation" \
  -q "dispatcher statfileslevel invalidate html cache" \
  -q "publish 4503 updated but public domain stale" \
  --limit 8
```

### Step 4: Read Historical Root Causes & Resolutions
Fetch full details for the top 2–3 most relevant tickets:

```bash
python scripts/ams_client.py ticket AMS-1001
```

Compare whether the historical `description` matches the current environment and symptoms, then extract concrete hypotheses from `root_cause` and `resolution`.

### Step 5: Confirm or Override Category & Verify in Source Code
1. Decide whether the evidence confirms the predicted `category` or points to one of `alternatives[]` (or an unindexed novel issue).
2. Inspect the live codebase/configuration following `suggested_skill` (e.g. check `publish_farm.any`, `oak:index`, `@Component` SCR references, or OSGi `cfg.json`).
3. Present your final RCA report clearly separating:
   - **Verified Root Cause** (backed by file/line references in the repo)
   - **Historical Precedents** (`AMS-xxxx` citations and how they relate)
   - **Human Review Escalation** (if confidence remains uncertain or logs are required from production)
