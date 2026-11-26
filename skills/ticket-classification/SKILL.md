---
name: ticket-classification
description: Automated triage and category routing for incoming AEM / AMS tickets with calibrated confidence, duplicate detection, and human-in-the-loop escalation. Use when labeling, routing, or pre-grooming ticket backlogs.
---

# Ticket Classification & Triage Skill

Classify incoming AEM/AMS tickets against the controlled taxonomy in `categories.yaml` via the local **AMS Knowledge Platform** (`http://127.0.0.1:8000`).

> **ANTI-FORCED-CLASSIFICATION RULE:**
> Never force an uncertain ticket into a category just to achieve 100% label coverage. Whenever `requires_human_review` is `true`, explicitly flag the ticket for human triage review alongside the top candidate hypotheses and evidence tickets.

## Workflow

### 1. Inspect Available Taxonomy (Optional Context)
List valid categories and their keywords/subcategories:

```bash
python scripts/ams_client.py categories
python scripts/ams_client.py categories --id caching
# Or via curl.exe:
curl.exe -s http://127.0.0.1:8000/api/v1/categories
```

### 2. Run Classification
Submit `title` and `description` to `/api/v1/classify`:

```bash
python scripts/ams_client.py classify \
  --title "<incoming ticket title>" \
  --description "<incoming symptom description>"
```

### 3. Interpret Triage Signals
Evaluate the JSON response before applying labels or routing:

| Signal | Action |
|---|---|
| `potential_duplicate == true` | Flag as likely duplicate of `duplicate_ticket_id`; fetch `/api/v1/tickets/{duplicate_ticket_id}` to confirm symptom overlap. |
| `requires_human_review == false` (`confidence >= 0.60` and margin `>= 0.15`) | High-confidence triage: assign `category`, `subcategory`, and route to `suggested_skill`. |
| `requires_human_review == true` | Escalate to human triage queue. Report `review_reasons` (`low_confidence`, `narrow_margin`, `weak_domain_signal`) and show top `alternatives[]`. |

### 4. Output Format
Provide a structured triage summary:
- **Recommended Category / Subcategory:** `<category>` / `<subcategory>` (`confidence`)
- **Suggested Investigation Skill:** `<suggested_skill>`
- **Duplicate Check:** `None` or `Potential duplicate of <ticket_id>`
- **Escalation Status:** `Auto-routable` vs `Requires Human Review (<review_reasons>)`
- **Supporting Evidence:** Top 2–3 `evidence[]` ticket IDs with similarity scores (note: treat as historical hints, verify against source if investigating).
