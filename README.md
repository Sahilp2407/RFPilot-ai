# RFPilot AI — Enterprise RFP Response Draft Agent

> **Synthetic Data Disclaimer:** All company capabilities, case studies, past proposals, and sample RFPs in this repository belong to **TechNova Solutions**, a fictional demonstration company created strictly for educational and architectural demonstration purposes. None of these records represent real Accenture documents or actual client engagements.

---

## 1. Problem Statement & Objectives

### Problem Statement
Enterprise sales and pre-sales teams receive hundreds of complex Requests for Proposals (RFPs) each year. Manually reading multi-page RFPs, searching past winning and losing proposals, locating relevant case studies, verifying approved company capabilities, and drafting compliant responses is slow, error-prone, and risks ungrounded or out-of-scope commitments.

### Project Objectives
- **Automate Section-Aware RFP Drafting:** Parse uploaded PDF and DOCX RFPs, extract structured sections and requirements, and generate section-wise proposal drafts.
- **Ground Every Claim in Verified Evidence:** Use section-aware RAG (LangChain + ChromaDB) exposed through a custom **Model Context Protocol (MCP)** server (`stdio` transport) so every capability and client reference is backed by a traceable `doc_id`.
- **Enforce Enterprise Guardrails in Backend Code:** Reject unsupported capability claims, enforce `PUBLIC < INTERNAL < RESTRICTED` approval tiers and `team_scope` boundaries, flag missing information as explicit gaps, and record sanitized audit logs.
- **Mandate Human-in-the-Loop (HITL) Governance:** Pause LangGraph execution at `sales_review` (`interrupt`/`resume`) so human reviewers can edit, approve, reject, or request revisions before unlocking DOCX/PDF export.

---

## 2. System Architecture Diagram

```mermaid
flowchart TB
    subgraph UI["Presentation Layer (Streamlit — 9-Page SaaS UI)"]
        P1["Dashboard / Upload RFP / RFP Analysis"]
        P2["Agent Processing / Draft Browser / Source Library"]
        P3["Sales Review & DOCX-PDF Export / Evaluation / Audit Logs"]
    end

    subgraph ORCH["Orchestration Layer (LangGraph StateGraph)"]
        LG["7-Node StateGraph + SqliteSaver Checkpointer"]
        HITL["sales_review interrupt() / Command(resume)"]
    end

    subgraph AGENT["Typed AI & Guardrail Layer (Pydantic AI + Backend Rules)"]
        PA["SectionExtractor | WinThemeExtractor | ResponseDrafter"]
        GR["7 Backend Guardrails (Input, Scope, Capability, Tier, Citation, Gap, Audit)"]
    end

    subgraph MCP["Tool Layer (Official Python MCP SDK)"]
        CLI["MCPKnowledgeClient (stdio_client + ClientSession)"]
        SRV["MCPServer (rfpilot-knowledge-server — 6 Tools)"]
    end

    subgraph DATA["Persistence & Retrieval Layer"]
        CHROMA["ChromaDB (Persistent Vector Store + Governance Filters)"]
        SQLITE["SQLite (Documents, Runs, Drafts, Sanitized Audit Logs)"]
    end

    UI --> ORCH
    ORCH --> AGENT
    ORCH --> CLI
    CLI <-->|"stdio JSON-RPC"| SRV
    SRV --> CHROMA
    SRV --> SQLITE
    ORCH --> SQLITE
```

---

## 3. LangGraph Workflow Diagram

```mermaid
graph TD
    START([START]) --> parse_rfp
    parse_rfp["1. parse_rfp (Input Validation + PDF/DOCX Load)"] --> extract_sections
    extract_sections["2. extract_sections (Pydantic AI + Scope Check)"] -->|In Scope| retrieve_past_wins
    extract_sections -->|Out of Scope| END_OOS([END: Rejected])
    retrieve_past_wins["3. retrieve_past_wins (Single-Session stdio MCP)"] --> extract_win_themes
    extract_win_themes["4. extract_win_themes (Wins & Loss Pitfalls)"] --> draft_response
    draft_response["5. draft_response (Per-Section Grounded Draft)"] --> validate_response
    validate_response["6. validate_response (Deterministic + Semantic Guardrails)"]
    validate_response -->|Retryable Violation| draft_response
    validate_response -->|Passed / Max Retries| sales_review
    sales_review["7. sales_review (HITL interrupt / resume)"]
    sales_review -->|Revision Requested| draft_response
    sales_review -->|Approved / Rejected| END_DONE([END])
```

---

## 4. RAG Pipeline Explanation

1. **Document Loading (`src/rfpilot/ingestion/loaders.py`):**
   - **PDFs:** Loaded page-by-page via LangChain `PyPDFLoader`, preserving 1-based `page_number`.
   - **DOCX:** Loaded via `python-docx`, preserving `Heading 1/2/3` markers and table rows (`page_number="N/A"`).
2. **Section-Aware Chunking (`src/rfpilot/ingestion/chunker.py`):**
   - Splits along heading boundaries, classifies each block into normalized `section_type` (`executive_summary`, `technical_architecture`, `security_compliance`, `delivery_methodology`, `pricing_commercial`, `team_credentials`, `general`), and applies `RecursiveCharacterTextSplitter(chunk_size=900, chunk_overlap=150)`.
   - Preserves full metadata and deterministic `chunk_id` (`<doc_id>__chunk_<idx>`) on every chunk.
3. **Deduplication & Persistent Storage (`src/rfpilot/ingestion/indexer.py`, `src/rfpilot/storage/chroma_store.py`):**
   - Computes SHA-256 `content_hash` in SQLite to skip unchanged documents on re-ingestion.
   - Stores embeddings (configurable `huggingface` `all-MiniLM-L6-v2`, `openai`, or `google`) in a persistent ChromaDB collection scoped to the embedding model name.
4. **Governed Section-Aware Retrieval:**
   - Pre-filters ChromaDB queries by `conf_rank <= user_clearance_rank` and `team_scope` (`[user_scope, "all"]`), plus optional `industry`, `doc_type`, `outcome`, and `section_type` (with a governance-safe section-agnostic fallback).
   - Every `RetrievedChunk` returns `doc_id`, `source_filename`, `page_number`, `chunk_id`, `approval_tier`, and bounded `similarity_score`.

---

## 5. MCP Server Documentation

Implemented in [mcp_server/server.py](file:///Users/sahilpandey/Documents/RFPilot/mcp_server/server.py) using `mcp.server.mcpserver.MCPServer` over `stdio` transport. See [mcp_server/README.md](file:///Users/sahilpandey/Documents/RFPilot/mcp_server/README.md) for standalone startup and MCP Inspector instructions.

| MCP Tool | Purpose | Governance Enforced |
| :--- | :--- | :--- |
| `search_past_rfps` | Section-aware search over past wins/losses | `team_scope`, `user_clearance`, `outcome` |
| `search_case_studies` | Industry-filtered TechNova case studies | `team_scope`, `user_clearance`, `industry` |
| `get_company_capabilities` | Approved capabilities & security baselines | `team_scope`, `user_clearance` |
| `get_win_loss_status` | Portfolio win/loss counts & accessible IDs | Filters out unauthorized `RESTRICTED` docs |
| `check_document_approval` | Pre-check document existence & authorization | Logs `BLOCK` audit event on denial |
| `get_document_details` | Full metadata for authorized documents | Raises `ToolError` (`Access denied`) if unauthorized |

---

## 6. Pydantic Schemas Documentation

Defined in [src/rfpilot/schemas/](file:///Users/sahilpandey/Documents/RFPilot/src/rfpilot/schemas/):
- `RFPSection` & `ExtractedRFP`: Structured RFP metadata, normalized `section_type`, and extracted requirements.
- `WinTheme` & `WinThemeSet`: Differentiating themes grounded in `supporting_doc_ids` and `pitfall_to_avoid` from past losses.
- `CapabilityReference`: Explicit capability claim linked to `source_doc_id` and `approval_tier`.
- `SourceCitation`: Traceable reference (`doc_id`, `source_filename`, `doc_type`, `approval_tier`, `page_number`, `relevant_excerpt`).
- `ResponseGap`: Structured gap disclosure (`gap_id`, `requirement`, `reason`, `severity`, `recommended_owner`).
- `DraftSection` & `RFPResponseDraft`: Section-level and full-proposal typed outputs validated by Pydantic AI.

---

## 7. Guardrails Explanation

All 7 guardrails are enforced in backend Python code ([guardrails.py](file:///Users/sahilpandey/Documents/RFPilot/src/rfpilot/agents/guardrails.py), [sqlite_store.py](file:///Users/sahilpandey/Documents/RFPilot/src/rfpilot/storage/sqlite_store.py), and [workflow.py](file:///Users/sahilpandey/Documents/RFPilot/src/rfpilot/graph/workflow.py)):
1. **Capability Grounding:** Rejects unverified `CapabilityReference` entries and unsupported claims (e.g., `FedRAMP High`, `air-gapped classified`, `100% autonomous`).
2. **Confidentiality:** Enforces `PUBLIC < INTERNAL < RESTRICTED` before ChromaDB retrieval and blocks citations exceeding caller clearance.
3. **Team Scope:** `validate_rfp_scope` rejects out-of-scope RFPs in `extract_sections` before `retrieve_past_wins` accesses sensitive documents.
4. **Citation Validation:** Rejects fabricated `doc_id`s not present in retrieved MCP evidence and blocks uncited drafts when evidence exists.
5. **Hallucination Protection:** Blocks drafts with empty evidence unless `missing_information` / `response_gaps` are explicitly reported.
6. **Input Validation:** `validate_uploaded_rfp_input` rejects path traversal, unsupported extensions, 0-byte or oversized (>15 MB) files, malformed documents, and prompt-injection patterns.
7. **Sanitized Audit Logging:** Redacts `api_key`, `secret`, `token`, `password`, and truncates long raw text before persisting to SQLite `audit_logs`.

---

## 8. Installation & Execution Instructions

### Prerequisites
- Python 3.10+ (tested on `3.10.13`)

### macOS / Linux Setup
```bash
# 1. Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment variables
cp .env.example .env
# Edit .env with your API key (see Section 9)

# 4. Generate synthetic KB + 5 evaluation RFPs and seed ChromaDB
python eval/generate_technova_library.py
python eval/generate_samples.py
python eval/seed_kb.py

# 5. Launch the Streamlit application
streamlit run app.py
```

### Windows (PowerShell) Setup
```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment variables
Copy-Item .env.example .env
# Edit .env with your API key

# 4. Generate synthetic KB + 5 evaluation RFPs and seed ChromaDB
python eval\generate_technova_library.py
python eval\generate_samples.py
python eval\seed_kb.py

# 5. Launch the Streamlit application
streamlit run app.py
```

### Run All Tests
```bash
pytest -v tests
```

### Standalone MCP Server & Inspection
```bash
PYTHONPATH=src:. python -m mcp_server.server
# Or inspect interactively:
PYTHONPATH=src:. npx @modelcontextprotocol/inspector .venv/bin/python -m mcp_server.server
```

---

## 9. Environment Variables (`.env.example`) & API Key Setup

Copy `.env.example` to `.env` (never commit `.env`):
- **OpenAI:** Set `LLM_PROVIDER=openai`, `LLM_MODEL=gpt-4o-mini`, and `OPENAI_API_KEY=...`
- **Google Gemini:** Set `LLM_PROVIDER=google-gla`, `LLM_MODEL=gemini-2.5-flash`, and `GEMINI_API_KEY=...`
- **Anthropic:** Set `LLM_PROVIDER=anthropic`, `LLM_MODEL=claude-3-5-sonnet-latest`, and `ANTHROPIC_API_KEY=...`
- **Local Ollama / OpenAI-Compatible:** Set `LLM_PROVIDER=openai-compatible`, `OPENAI_BASE_URL=http://localhost:11434/v1`, `LLM_MODEL=llama3.1`
- **Embeddings:** Defaults to `EMBEDDING_PROVIDER=huggingface` (`all-MiniLM-L6-v2`), which runs locally without an API key.

---

## 10. Sample Dataset Documentation

- **18 TechNova Solutions KB Documents (`data/synthetic_kb/`):** 5 past wins, 3 past losses, 5 case studies, 3 capability documents, and 2 security/compliance documents in PDF and DOCX formats, indexed via [manifest.json](file:///Users/sahilpandey/Documents/RFPilot/data/synthetic_kb/manifest.json). See [data/synthetic_kb/README.md](file:///Users/sahilpandey/Documents/RFPilot/data/synthetic_kb/README.md).
- **5 Evaluation RFPs (`eval/sample_rfps/`) & Ground Truth (`eval/ground_truth/`):** Mix of DOCX and PDF RFPs covering Cloud Banking, Data/AI Retail, SAP ERP Manufacturing, Managed SOC Cybersecurity, and a Healthcare Gap/Guardrail stress test.

---

## 11. Evaluation Methodology & Actual Test Results

- **Pytest Suite (`pytest -v tests/`):** **31 passed, 0 failed** in 65.46s covering ingestion/parsing, ChromaDB governance filters, all 6 `stdio` MCP tools, all 7 backend guardrails, LangGraph 7-node HITL interrupt/resume, Streamlit 9-page `AppTest`, and DOCX/PDF export gating.
- **5-RFP Evaluation (`python eval/run_qa_eval.py`):** Executed with real PDF/DOCX loading, real `stdio` MCP retrieval from ChromaDB, real LangGraph orchestration, and deterministic `FunctionModel` (due to no external LLM key in `.env`):
  - Section Identification Coverage: **1.000** (`19/19`)
  - Ground-Truth Structural Coverage: **1.000** (`19/19`)
  - Source Citation Validity: **1.000** (`23/23`)
  - Capability Grounding Pass Rate: **1.000** (`19/19`)
  - Unauthorized Reference Rejection Rate: **1.000** (`2/2`)
  - Out-of-Scope Rejection Rate: **1.000** (`2/2`)
  - Human Review Completion: **5/5 approved**

---

## 12. Known Limitations

1. **LLM Evaluation Without External Key:** In this offline/no-key environment, LLM reasoning nodes were verified using Pydantic AI `TestModel` and `FunctionModel`. Live semantic drafting quality depends on configuring a real LLM provider key in `.env`.
2. **Screenshots:** Headless Chrome screenshot capture was blocked inside the sandboxed container; see [docs/screenshots/README.md](file:///Users/sahilpandey/Documents/RFPilot/docs/screenshots/README.md) to capture UI screenshots locally.
3. **Single-User Local SQLite:** SQLite + local ChromaDB are designed for single-machine/college demonstration; multi-tenant production would use PostgreSQL + managed vector storage.

---

## 13. Presentation & Submission Guides
- [Demo Walkthrough & Viva Q&A](file:///Users/sahilpandey/Documents/RFPilot/docs/DEMO_AND_VIVA.md)
- [Hinglish Project Explanation Script](file:///Users/sahilpandey/Documents/RFPilot/docs/HINGLISH_EXPLANATION.md)
