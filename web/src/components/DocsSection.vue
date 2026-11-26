<script setup>
import { ref } from 'vue'

const props = defineProps({
  lang: { type: String, required: true },
  t: { type: Object, required: true },
})

const copiedKey = ref('')

async function copySnippet(key, text) {
  try {
    await navigator.clipboard.writeText(text)
    copiedKey.value = key
    setTimeout(() => {
      if (copiedKey.value === key) copiedKey.value = ''
    }, 1800)
  } catch {
    // ignore clipboard errors in restricted contexts
  }
}

const mcpConfigJson = `{
  "mcpServers": {
    "ams-knowledge-platform": {
      "command": "c:/Users/huunh/Downloads/ticket-triagle/.venv/Scripts/python.exe",
      "args": ["-m", "app.mcp_server", "--transport", "stdio"],
      "cwd": "c:/Users/huunh/Downloads/ticket-triagle"
    }
  }
}`

const opsCommands = `# 1. Ingest tickets.jsonl into SQLite FTS5 + ONNX embeddings
.venv\\Scripts\\python.exe -m ingestion.ingest

# 2. Run FastAPI REST Server (Swagger at /docs)
.venv\\Scripts\\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000

# 3. Run MCP Server (stdio) for Copilot / Claude / Antigravity
.venv\\Scripts\\python.exe -m app.mcp_server --transport stdio

# 4. Run Quantitative Search & Classify Benchmark
.venv\\Scripts\\python.exe -m eval.eval`

const cliExamples = `# Health check
.venv\\Scripts\\python.exe scripts/ams_client.py health

# Multi-query hybrid search
.venv\\Scripts\\python.exe scripts/ams_client.py search \\
  -q "visitors see old banner after publish" \\
  -q "dispatcher statfileslevel invalidate" --limit 5

# Classify incoming ticket
.venv\\Scripts\\python.exe scripts/ams_client.py classify \\
  --title "Stale HTML on publish" \\
  --description "Published page updated on 4503 but CDN serves old HTML"`

const mcpTools = [
  {
    name: 'health()',
    en: 'Returns service status, version, indexed ticket count, and embedding model name.',
    vi: 'Trả về trạng thái hệ thống, phiên bản, tổng số ticket đã nạp và tên model embedding.',
  },
  {
    name: 'search_tickets(query, limit=10, category=None)',
    en: 'Hybrid BM25 (FTS5 + AEM synonyms) + Cosine Vector search merged via RRF (k=60).',
    vi: 'Tìm kiếm Hybrid BM25 (FTS5 + từ đồng nghĩa AEM) kết hợp Cosine Vector qua RRF (k=60).',
  },
  {
    name: 'get_ticket(ticket_id)',
    en: 'Fetches full description, root_cause, and resolution for a historical ticket ID.',
    vi: 'Lấy chi tiết mô tả triệu chứng, nguyên nhân gốc rễ (root_cause) và cách xử lý.',
  },
  {
    name: 'list_categories() / get_category(category_id)',
    en: 'Lists all AEM taxonomy categories with counts, keywords, subcategories, and suggested_skill.',
    vi: 'Liệt kê toàn bộ danh mục AEM kèm số lượng ticket, từ khóa, danh mục con và suggested_skill.',
  },
  {
    name: 'classify_ticket(title, description)',
    en: 'Predicts category + confidence, flags potential_duplicate (>=0.90), and sets requires_human_review.',
    vi: 'Dự đoán danh mục + độ tin cậy, gắn cờ trùng lặp (>=0.90) và cờ cần con người duyệt.',
  },
  {
    name: 'Resource: ams://health | Prompt: ams_rca_workflow',
    en: 'Exposes live KB health as an MCP Resource and a guided 4-step RCA Prompt template.',
    vi: 'Cung cấp trạng thái KB dưới dạng MCP Resource và mẫu Prompt 4 bước điều tra RCA.',
  },
]

const restEndpoints = [
  { method: 'GET', path: '/api/v1/search?q=&limit=10&category=', en: 'Hybrid BM25 + Vector RRF search', vi: 'Tìm kiếm Hybrid BM25 + Vector RRF' },
  { method: 'GET', path: '/api/v1/tickets/{id}', en: 'Full historical ticket detail', vi: 'Chi tiết đầy đủ một ticket lịch sử' },
  { method: 'GET', path: '/api/v1/categories', en: 'List categories with ticket counts', vi: 'Danh sách danh mục kèm số lượng ticket' },
  { method: 'GET', path: '/api/v1/categories/{id}', en: 'Keywords, subcategories & suggested_skill', vi: 'Từ khóa, danh mục con & suggested_skill' },
  { method: 'POST', path: '/api/v1/classify', en: 'Classify {title, description} with triage gates', vi: 'Phân loại {title, description} kèm ngưỡng an toàn' },
  { method: 'GET', path: '/api/v1/health', en: 'Service version, ticket count & model', vi: 'Phiên bản, số ticket & tên model' },
]
</script>

<template>
  <div class="panel-body">
    <div class="card">
      <h2>{{ t.docs.title }}</h2>
      <p class="muted">{{ t.docs.subtitle }}</p>
    </div>

    <!-- 1. Overview -->
    <div class="card">
      <h3>{{ t.docs.sections.overviewTitle }}</h3>
      <p>{{ t.docs.sections.overviewBody }}</p>
      <div class="grid-3">
        <div class="alert">
          <strong>{{ lang === 'vi' ? 'Chỉ index triệu chứng' : 'Symptom-Only Index' }}</strong>
          <p class="muted" style="margin: 0.35rem 0 0">
            {{
              lang === 'vi'
                ? 'Chỉ title + description được đưa vào FTS5 và embeddings.npy; root_cause & resolution chỉ trả về sau khi khớp.'
                : 'Only title + description are indexed in FTS5 and embeddings.npy; root_cause & resolution are returned strictly post-match.'
            }}
          </p>
        </div>
        <div class="alert">
          <strong>{{ lang === 'vi' ? 'Chi phí $0 Local CPU' : '$0 Local CPU Stack' }}</strong>
          <p class="muted" style="margin: 0.35rem 0 0">
            {{
              lang === 'vi'
                ? 'FastAPI + SQLite FTS5 (porter) + fastembed (BAAI/bge-small-en-v1.5 ONNX) + NumPy brute-force cosine.'
                : 'FastAPI + SQLite FTS5 (porter) + fastembed (BAAI/bge-small-en-v1.5 ONNX) + NumPy brute-force cosine.'
            }}
          </p>
        </div>
        <div class="alert">
          <strong>{{ lang === 'vi' ? 'Chống ép phân loại' : 'Anti-Forced-Classification' }}</strong>
          <p class="muted" style="margin: 0.35rem 0 0">
            {{
              lang === 'vi'
                ? 'Signal Strength Gate (γ) hạ confidence về gần 0 nếu ticket lạ, buộc bật requires_human_review.'
                : 'Signal Strength Gate (γ) scales down confidence on weak/out-of-domain inputs and routes them to human review.'
            }}
          </p>
        </div>
      </div>
    </div>

    <!-- 2. Architecture -->
    <div class="card">
      <h3>{{ t.docs.sections.archTitle }}</h3>
      <p>{{ t.docs.sections.archBody }}</p>
      <pre>
tickets.jsonl + categories.yaml
      └─ ingestion/ingest.py ─┬─ data/ams_kb.db (SQLite + FTS5 porter unicode61)
                              └─ data/embeddings.npy + ids.json + meta.json

Shared Core Services (app/services/)
  ├─ SearchService   : AEM Synonyms + BM25 top-30 ∥ Cosine top-30 ─▶ RRF (k=60)
  └─ ClassifyService : Top-10 Weighted Vote + Keyword Boost + Signal Gate (γ) + Duplicate (>=0.90)
        │
        ├──▶ FastAPI REST API (app/main.py :8000) ──▶ Vue 3 Web UI / scripts/ams_client.py / curl
        └──▶ FastMCP Server   (app/mcp_server.py) ──▶ VS Code Copilot / Antigravity / Claude Code</pre>
    </div>

    <!-- 3. MCP Tools -->
    <div class="card">
      <h3>{{ t.docs.sections.mcpToolsTitle }}</h3>
      <div class="table-wrapper" tabindex="0" role="region" aria-label="MCP Tools">
        <table>
          <thead>
            <tr>
              <th>MCP Tool / Resource</th>
              <th>{{ lang === 'vi' ? 'Chức năng' : 'Behavior' }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="tool in mcpTools" :key="tool.name">
              <th><code>{{ tool.name }}</code></th>
              <td :data-label="lang === 'vi' ? 'Chức năng' : 'Behavior'">
                {{ lang === 'vi' ? tool.vi : tool.en }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 4. MCP Config -->
    <div class="card">
      <h3>{{ t.docs.sections.mcpConfigTitle }}</h3>
      <p class="muted">{{ t.docs.sections.mcpConfigNote }}</p>
      <div class="code-block-wrap">
        <button type="button" class="btn sm copy-btn" @click="copySnippet('mcp', mcpConfigJson)">
          {{ copiedKey === 'mcp' ? t.docs.copied : t.docs.copy }}
        </button>
        <pre>{{ mcpConfigJson }}</pre>
      </div>
    </div>

    <!-- 5. REST API & CLI -->
    <div class="card">
      <h3>{{ t.docs.sections.restTitle }}</h3>
      <div class="table-wrapper" tabindex="0" role="region" aria-label="REST API Endpoints" style="margin-bottom: 1rem">
        <table>
          <thead>
            <tr>
              <th>Method</th>
              <th>Endpoint</th>
              <th>{{ lang === 'vi' ? 'Mô tả' : 'Description' }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="ep in restEndpoints" :key="ep.path">
              <th><span class="badge">{{ ep.method }}</span></th>
              <td data-label="Endpoint"><code>{{ ep.path }}</code></td>
              <td :data-label="lang === 'vi' ? 'Mô tả' : 'Description'">
                {{ lang === 'vi' ? ep.vi : ep.en }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="code-block-wrap">
        <button type="button" class="btn sm copy-btn" @click="copySnippet('cli', cliExamples)">
          {{ copiedKey === 'cli' ? t.docs.copied : t.docs.copy }}
        </button>
        <pre>{{ cliExamples }}</pre>
      </div>
    </div>

    <!-- 6. Operations -->
    <div class="card">
      <h3>{{ t.docs.sections.commandsTitle }}</h3>
      <div class="code-block-wrap">
        <button type="button" class="btn sm copy-btn" @click="copySnippet('ops', opsCommands)">
          {{ copiedKey === 'ops' ? t.docs.copied : t.docs.copy }}
        </button>
        <pre>{{ opsCommands }}</pre>
      </div>
    </div>
  </div>
</template>
