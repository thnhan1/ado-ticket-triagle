# Architecture — AMS Knowledge Platform

Tài liệu này mô tả chi tiết **Tech Stack**, **Kiến trúc tổng thể**, **Luồng dữ liệu** và **Thiết kế các tầng** của hệ thống **AMS Knowledge Platform** — nền tảng tìm kiếm tri thức và phân loại ticket AEM/AMS chạy 100% local trên CPU với chi phí **\$0**.

---

## 1. Tech Stack

### Backend & Retrieval Engine (Python 3.11+)
| Thành phần | Công nghệ / Phiên bản | Vai trò |
|---|---|---|
| **Runtime & Env** | Python 3.11 (`uv` + `.venv`) | Môi trường cô lập, tương thích prebuilt wheel ONNX trên Windows |
| **Web API** | `FastAPI` (`>=0.115.0`) + `Uvicorn` | Cung cấp 6 REST endpoints `/api/v1/*`, Swagger `/docs`, và `CORSMiddleware` |
| **MCP Server** | `mcp` (`>=1.0.0`, `MCPServer`) | Bọc cùng service container để IDE/Agent (Copilot, Claude, Antigravity) gọi qua `stdio` / `sse` / `streamable-http` |
| **Lexical Search** | `SQLite 3` + `FTS5` (`porter unicode61`) | Đánh chỉ mục toàn văn và xếp hạng BM25 với trọng số `title=2.0`, `description=1.0` |
| **Semantic Embedding** | `fastembed` (`BAAI/bge-small-en-v1.5`, ONNX CPU) | Sinh vector 384 chiều chuẩn hoá L2 hoàn toàn offline sau lần tải cache đầu tiên |
| **Vector Index** | `NumPy` (`float32` brute-force cosine) | Tính tích vô hướng trực tiếp trên RAM (`embeddings.npy`), đủ nhanh cho vài nghìn ticket |
| **Validation & Config** | `Pydantic v2`, `PyYAML`, `dataclasses` | Kiểm tra schema `tickets.jsonl`, `categories.yaml` và cấu hình qua biến môi trường |
| **Testing** | `pytest`, `httpx` (`TestClient`) | Unit tests & integration tests độc lập với `DeterministicTestEmbedder` |

### Frontend Web UI (`web/`)
| Thành phần | Công nghệ / Phiên bản | Vai trò |
|---|---|---|
| **Framework** | `React 19` (`^19.1.0`) + `react-dom` | Giao diện Triage & Classify, Hybrid Search, Categories và Docs/MCP song ngữ **EN / VI** |
| **Build & Dev Server** | `Vite` (`^6.0.5`) + `@vitejs/plugin-react` | Dev server tại `:5173` kèm proxy `/api -> http://127.0.0.1:8000` |
| **Styling** | `Tailwind CSS v4` (`@tailwindcss/vite` `^4.1.0`) + `styles.css` | Giao diện Azure DevOps / Fluent, hỗ trợ light/dark mode, native `<dialog>`, responsive table |

### Agent Integration & CLI
- **Agent Skills (`skills/`)**: Chuẩn `SKILL.md` cho `ams-rca-finding`, `ticket-classification`, `historical-ticket-search`.
- **CLI Helper (`scripts/ams_client.py`)**: Python standard library (`urllib.request`, `argparse`) — hỗ trợ multi-query expansion an toàn trên Windows PowerShell & Bash.

---

## 2. Kiến trúc tổng thể (System Architecture)

Logic nghiệp vụ được đóng gói hoàn toàn trong tầng `app/services/` và dùng chung bởi cả **FastAPI** (`app/main.py`) lẫn **MCPServer** (`app/mcp_server.py`), không trùng lặp code.

```mermaid
flowchart TB
    subgraph Offline["1. Offline Validation & Ingestion"]
        CAT["knowledge/categories.yaml"] --> VAL["ingestion/validate.py"]
        TKT["knowledge/tickets.jsonl"] --> VAL
        VAL --> ING["ingestion/ingest.py"]
        ING -->|"title + description ONLY"| DB["data/ams_kb.db\n(SQLite + FTS5 porter)"]
        ING -->|"bge-small-en-v1.5 L2-norm"| NPY["data/embeddings.npy\n+ ids.json + meta.json"]
    end

    subgraph Core["2. Shared Core Container (AppContainer)"]
        direction TB
        REPOS["Repositories Layer\n• TicketRepository (SQLite/FTS5)\n• VectorRepository (NumPy)\n• CategoryRepository (YAML)"]
        EMB["FastEmbedService\n(ONNX CPU)"]
        SRCH["SearchService\nBM25 top-30 || Cosine top-30\n-> RRF (k=60)"]
        CLS["ClassifyService\nTop-10 Vote + Keyword Boost\n+ Signal Gate (γ) + Duplicate Check"]

        REPOS --> SRCH
        EMB --> SRCH
        SRCH --> CLS
        REPOS --> CLS
    end

    DB --> REPOS
    NPY --> REPOS
    CAT --> REPOS

    subgraph Interfaces["3. Delivery Interfaces"]
        REST["FastAPI REST API\n(app/main.py :8000)\n/api/v1/* + /docs"]
        MCP["MCP Server\n(app/mcp_server.py)\nstdio / sse / streamable-http"]
        VUE["React 19 Web UI\n(web/ :5173)\nAzure DevOps Theme + EN/VI"]
        CLI["scripts/ams_client.py\n& Agent Skills (skills/)"]
    end

    Core --> REST
    Core --> MCP
    REST <-->|"HTTP / Vite Proxy"| VUE
    REST <-->|"HTTP"| CLI
    MCP <-->|"MCP Protocol"| IDE["VS Code Copilot / Claude / Antigravity"]
```

---

## 3. Cấu trúc thư mục & Trách nhiệm từng lớp

```text
ticket-triagle/
├── app/
│   ├── config.py                  # Settings & ngưỡng thuật toán (hỗ trợ env vars AMS_*)
│   ├── schemas.py                 # Pydantic request/response contracts
│   ├── main.py                    # FastAPI app factory, CORS, lifespan & build_container()
│   ├── mcp_server.py              # MCPServer wrapper (5 tools, 1 resource, 1 prompt)
│   ├── api/
│   │   └── routes.py              # Lớp HTTP mỏng (/api/v1/health, search, tickets, categories, classify)
│   ├── repositories/
│   │   ├── ticket_repo.py         # Truy vấn SQLite + sanitize FTS5 + mở rộng từ đồng nghĩa AEM
│   │   ├── vector_repo.py         # Nạp embeddings.npy & tính exact cosine qua dot product
│   │   └── category_repo.py       # Đọc & cache taxonomy từ categories.yaml
│   └── services/
│       ├── embedding_service.py   # Giao thức EmbedderProtocol & FastEmbedService (L2-norm)
│       ├── search_service.py      # Hợp nhất BM25 + Vector bằng Reciprocal Rank Fusion
│       └── classify_service.py    # k-NN voting + keyword rules + Signal Gate + duplicate check
├── ingestion/
│   ├── validate.py                # Kiểm tra schema bắt buộc, trùng ID, category/subcategory hợp lệ
│   └── ingest.py                  # Pipeline sinh SQLite FTS5 + embeddings.npy + meta.json
├── knowledge/
│   ├── categories.yaml            # Taxonomy 6 nhóm AEM/AMS (keywords, suggested_skill, subcategories)
│   ├── tickets.sample.jsonl       # Bộ 48 ticket mẫu (commit lên Git)
│   ├── tickets.jsonl              # Dữ liệu thật/đang chạy (được .gitignore)
│   └── golden.jsonl               # 44 truy vấn chuẩn để đo Recall@5 & MRR@5
├── eval/
│   └── eval.py                    # Benchmark Search + Stratified 80/20 Classify + OOD guardrail
├── scripts/
│   └── ams_client.py              # CLI stdlib hỗ trợ multi-query expansion
├── skills/                        # Agent Skills (ams-rca-finding, ticket-classification, historical-ticket-search)
├── tests/                         # 12 unit & integration tests (REST API, MCP, Search, Classify, Ingest)
└── web/                           # React 19 + Tailwind v4 + Vite frontend (App.jsx, Sidebar.jsx, Panels, TicketDialog)
```

---

## 4. Thiết kế thuật toán cốt lõi

### 4.1. Nguyên tắc Symptom-Only Indexing
- Chỉ trường **`title + description`** được đánh chỉ mục vào `tickets_fts` và nhúng vào `embeddings.npy`.
- Trường `root_cause` và `resolution` **chỉ lưu trong bảng `tickets`** để trả về sau khi tìm thấy ticket tương đồng, tránh rò rỉ thông tin giải pháp vào bước khớp triệu chứng.

### 4.2. Xử lý mô tả dài (`FastEmbedService` & `TicketRepository`)
- **Embedding Chunking + Mean Pooling (`embedding_service.py`)**: Khi `title + description` vượt quá `260` từ, `chunk_text_by_words(max_words=260, overlap_words=40)` tự động chia thành các đoạn gối đầu nhau (giữ dòng tiêu đề đầu tiên làm ngữ cảnh cho từng đoạn), nhúng bằng `BAAI/bge-small-en-v1.5` rồi lấy trung bình cộng và chuẩn hoá L2 thành 1 vector 384 chiều.
- **BM25 Token Budget (`ticket_repo.py`)**: `build_fts5_match_expression` giữ tối đa `64` token duy nhất (bỏ stopwords) để không đánh rơi mã lỗi ở phần cuối `description` dài.

### 4.3. Hybrid Retrieval (`SearchService`)
1. **Sanitize & Synonym Expansion (`ticket_repo.py`)**:
   - Tokenize chuỗi đầu vào thành từ an toàn (bọc ngoặc kép `"` để tránh lỗi cú pháp FTS5 khi gặp đường dẫn JCR như `/content/dam/...` hoặc ký tự `*`, `:`, `-`).
   - Mở rộng các nhóm từ đồng nghĩa AEM (`flush/invalidate/purge/statfile`, `activate/replicate/publish/distribute`, `osgi/bundle/felix/scr`, v.v.) bằng toán tử `OR`.
2. **Parallel Candidate Retrieval**:
   - **BM25**: Top 30 từ SQLite FTS5 (`bm25(tickets_fts, 2.0, 1.0)`).
   - **Vector**: Top 30 từ `embeddings @ query_vec` (cosine similarity trên vector đã chuẩn hoá L2).
3. **Reciprocal Rank Fusion (RRF)**:
   $$\text{score}(d) = \sum_{m \in \{\text{bm25}, \text{vec}\}} \frac{1}{60 + \text{rank}_m(d)}$$

### 4.4. Calibrated Classification, Imbalance & Multi-Label (`ClassifyService`)
1. **Imbalance-Mitigated Voting**: Lấy top 10 ứng viên từ Hybrid Search, giới hạn tối đa **3 phiếu láng giềng/category** (`MAX_NEIGHBORS_PER_CATEGORY = 3`), tính trọng số:
   $$w_i = \frac{\text{rrf\_score}_i \times \max(0,\, \text{sim}_i - \text{baseline})^2}{\sqrt{\text{rank}_i}}$$
   sau đó nhân với hệ số cân bằng tần suất nghịch đảo $\text{clamp}\!\left((\text{median\_count} / \text{cat\_count})^{0.35},\, 0.55,\, 1.65\right)$.
2. **Keyword Boost**: Cộng điểm thưởng có trần (`keyword_bonus_cap = 0.009`) khi `title + description` khớp biên từ với `keywords` trong `categories.yaml`.
3. **Signal Strength Gate ($\gamma$)**: Chặn lỗi *Forced Classification* trên ticket lạ/ngoài phạm vi bằng cách nhân xác suất tương đối với hệ số tín hiệu $\gamma \in [0, 1]$ tính từ `max_cosine` (`0.55..0.72`) và số từ khóa khớp. Nếu tín hiệu yếu, `confidence` bị hạ xuống gần `0` và bật `requires_human_review = true`.
4. **Multi-Label & Duplicate Detection**:
   - Khi $\gamma \ge 0.45$, các category thứ cấp đạt `conf >= max(0.22, 0.50 * best_conf)` và có bằng chứng từ khóa/láng giềng sẽ được đưa vào `predicted_categories` với `is_multi_label = true`.
   - Gắn `potential_duplicate = true` khi `max_cosine >= 0.90`.
   - Bật `requires_human_review = true` kèm `review_reasons` nếu `confidence < 0.60`, khoảng cách `top1 - top2 < 0.15`, hoặc `gamma < 0.50`.

---

## 5. Giao diện lập trình & Tích hợp

### 5.1. REST API (`app/api/routes.py`)
- `GET /api/v1/health` — Trạng thái, version, số ticket, tên model.
- `GET /api/v1/search?q=&limit=10&category=` — Tìm kiếm Hybrid RRF.
- `GET /api/v1/tickets/{ticket_id}` — Chi tiết đầy đủ ticket.
- `GET /api/v1/categories` & `GET /api/v1/categories/{category_id}` — Danh sách & chi tiết taxonomy.
- `POST /api/v1/classify` — Phân loại `{title, description}` kèm `predicted_categories`, `is_multi_label`, `evidence[]`, `alternatives[]`, `potential_duplicate`, `requires_human_review`.

### 5.2. Model Context Protocol (`app/mcp_server.py`)
- **Tools**: `health`, `search_tickets`, `get_ticket`, `list_categories`, `get_category`, `classify_ticket`.
- **Resource**: `ams://health`.
- **Prompt**: `ams_rca_workflow`.
- Chạy qua `python -m app.mcp_server --transport stdio` (hoặc `sse`, `streamable-http`).

---

## 6. Development Notes

- **Port mặc định (`8000`)**: Nếu cổng `8000` đang bị chiếm trên máy local, chạy Uvicorn ở cổng khác (ví dụ `--port 8015`), cập nhật `$env:AMS_API_URL` cho CLI hoặc nhập URL trực tiếp trên thanh header của Web UI.
- **Reload sau khi ingest**: `VectorRepository` và `CategoryRepository` giữ index trên RAM; sau mỗi lần chạy lại `ingestion.ingest` hoặc sửa `categories.yaml`, cần khởi động lại Uvicorn và tiến trình MCP server.
- **Windows PowerShell**: Dùng `npm.cmd` / `npx.cmd` trong `web/` nếu hệ thống chặn script `.ps1`.
- **Kiểm thử trước khi commit**: Chạy `.venv\Scripts\pytest.exe -v`, `.venv\Scripts\python.exe -m eval.eval`, và `npm.cmd run build` trong `web/`.
