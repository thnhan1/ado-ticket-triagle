---
name: historical-ticket-search
description: Search historical AEM / AMS incidents, bugs, root causes, and resolutions using hybrid BM25 + semantic RRF retrieval and multi-query expansion. Use when looking up past incidents, checking duplicates, or gathering precedent fixes.
---

# Historical Ticket Search Skill

Query the local **AMS Knowledge Platform** (`http://127.0.0.1:8000`) using hybrid lexical (BM25 + Porter stemmer + AEM synonyms) and semantic (`bge-small-en-v1.5` cosine) search fused via Reciprocal Rank Fusion (RRF).

> **IMPORTANT:**
> Only ticket **symptoms** (`title + description`) are indexed. Search using **what went wrong** (user-visible symptoms, error messages, HTTP codes, JCR paths), not assumed fixes. Treat returned `root_cause` and `resolution` fields as historical reference points that must be verified against current code/configs.

## Query Expansion Strategy

Single-phrasing queries can miss relevant historical tickets when reporters used different vocabulary. Always generate **3 to 5 complementary queries**:
1. **Plain symptom query:** What the author or end user observes (e.g., `"newly uploaded images missing from DAM search"`).
2. **Log / Exception query:** Exact Java class, HTTP status, or log snippet (e.g., `"AsyncIndexUpdate ntBaseLucene stalled"`).
3. **Subsystem / Architecture query:** Core AEM mechanism involved (e.g., `"Oak Lucene async index lag omniseach"`).

## Commands

### Multi-Query Search (Recommended)
Pass multiple `-q` flags to `scripts/ams_client.py` to merge and rank unique tickets across all query variants:

```bash
python scripts/ams_client.py search \
  -q "newly uploaded images missing from DAM search" \
  -q "Oak Lucene async index lag omnisearch" \
  -q "damAssetLucene reindex stalled" \
  --limit 10
```

### Category-Scoped Search
Restrict search to a known category (`caching`, `replication`, `oak-indexing`, `osgi-sling`, `dam-assets`, `auth-permissions`):

```bash
python scripts/ams_client.py search \
  -q "403 forbidden form submission publish" \
  --category auth-permissions \
  --limit 5
```

Or via `curl.exe`:
```bash
curl.exe -s "http://127.0.0.1:8000/api/v1/search?q=403+forbidden+csrf+token&category=auth-permissions&limit=5"
```

### Inspect Full Ticket Record
Retrieve the complete symptom description, `root_cause`, and `resolution` of any candidate ticket:

```bash
python scripts/ams_client.py ticket AMS-1018
# Or via curl.exe:
curl.exe -s http://127.0.0.1:8000/api/v1/tickets/AMS-1018
```
