# RFPilot AI — Beginner-Friendly User Guide

> **Disclaimer:** All company capabilities, case studies, past proposals, and sample RFPs included in this project belong to **TechNova Solutions**, a fictional demonstration company created for educational and demonstration purposes.

---

## 1. What RFPilot AI Does

Enterprise sales teams receive long Requests for Proposals (RFPs) and normally spend days reading them, searching old winning proposals, finding case studies, and checking what the company is actually allowed to promise.

**RFPilot AI** automates this drafting workflow safely:
1. Reads an uploaded **PDF** or **DOCX** RFP.
2. Breaks it into structured **sections and requirements**.
3. Searches TechNova Solutions' synthetic knowledge library using **RAG (ChromaDB)** via a custom **MCP Server**.
4. Extracts **Win Themes** from past wins and pitfalls from past losses.
5. Drafts a **source-grounded response** for each section with `[doc_id]` citations and explicit **Missing Information / Gaps**.
6. Runs **7 backend guardrails** to block fake citations, unsupported capability claims, out-of-scope RFPs, and restricted documents.
7. Pauses for **Human Sales Review** before letting you export the final **DOCX** or **PDF** proposal.

---

## 2. What Each Page Does (10 Pages)

| Page | Purpose |
| :--- | :--- |
| **1. Dashboard** | Shows live counts of processed RFPs, generated drafts, pending reviews, approved drafts, processing status, and recent audit activity. |
| **2. Upload RFP** | Upload a PDF/DOCX RFP (or pick one of the 5 sample RFPs), set `Team Scope` and `User Clearance`, validate the file, and start the AI agent. |
| **3. RFP Analysis** | View the extracted client name, industry, normalized sections, requirements, and any missing information gaps. |
| **4. AI Draft Generator** | Track real-time LangGraph node execution (`parse_rfp` → `sales_review`), MCP retrieval counts, synthesized win themes, warnings, and the live Mermaid graph. |
| **5. Draft Review & Approval** | Edit each section's text, inspect citations and gaps, mark sections `approved` / `revision_requested` / `rejected`, resume LangGraph, and download DOCX/PDF/Markdown. |
| **6. Past Responses Library** | Browse and semantically search past winning and losing RFP proposals (`won` / `lost`). |
| **7. Case Studies & Capabilities** | Browse and search case studies, capability sheets, and security/compliance baselines, seed the TechNova KB, or upload new documents. |
| **8. Evaluation Dashboard** | View the 5 sample RFPs and ground-truth outlines, run the evaluation benchmark, and run the automated guardrail test suite. |
| **9. Audit Logs** | Filterable, tamper-evident log of uploads, MCP calls, guardrail blocks, and human approvals (with API keys and long raw text redacted). |
| **10. Settings & Provider Configuration** | Check active LLM and embedding providers, see masked credential status, and test live LLM connectivity. |

---

## 3. Required Software & Dependencies

- **Operating System:** macOS (tested on macOS with Python `3.10.13`)
- **Python:** Python 3.10 or newer
- **Key Python Packages** (installed automatically via `requirements.txt`):
  - `streamlit` (Frontend UI)
  - `langgraph` & `langgraph-checkpoint-sqlite` (Stateful workflow & HITL)
  - `pydantic` & `pydantic-ai-slim` (Typed structured LLM outputs)
  - `langchain`, `langchain-community`, `langchain-text-splitters`, `langchain-chroma`, `langchain-huggingface`, `sentence-transformers` (Document loading, chunking, embeddings, RAG)
  - `chromadb` (Persistent vector database)
  - `mcp` (Official Python MCP SDK)
  - `pypdf` & `python-docx` (PDF and DOCX parsing & export)
  - `pytest` & `pytest-asyncio` (Automated testing)

---

## 4. How to Configure the API Key

1. Copy the template file:
   ```bash
   cp .env.example .env
   ```
2. Open `.env` in any text editor and add your key (never share or commit `.env`):
   - **For Google Gemini:**
     ```env
     LLM_PROVIDER=google
     LLM_MODEL=gemini-3.5-flash-lite
     GEMINI_API_KEY=your_gemini_api_key_here
     EMBEDDING_PROVIDER=huggingface
     EMBEDDING_MODEL=all-MiniLM-L6-v2
     ```
   - **For OpenAI:**
     ```env
     LLM_PROVIDER=openai
     LLM_MODEL=gpt-4o-mini
     OPENAI_API_KEY=your_openai_api_key_here
     EMBEDDING_PROVIDER=huggingface
     EMBEDDING_MODEL=all-MiniLM-L6-v2
     ```
3. You can verify the key in the app on **Settings & Provider Configuration** → **Test Configured LLM Provider**.

---

## 5. How to Start the Application on macOS

Open Terminal in the `RFPilot` folder and run:

```bash
source .venv/bin/activate
streamlit run app.py
```

**Expected Output:**
```text
  You can now view your Streamlit app in your browser.

  Local URL: http://localhost:8501
```

Open **http://localhost:8501** in your browser.

*(First-time setup only, if the database hasn't been seeded yet:)*
```bash
python eval/generate_technova_library.py
python eval/generate_samples.py
python eval/seed_kb.py
```

---

## 6. How to Upload a Sample RFP

1. In the left sidebar, click **Upload RFP**.
2. Keep `Team Scope` as `cloud` (or `all`) and `User Clearance` as `INTERNAL`.
3. Either drag-and-drop your own `.pdf` / `.docx` file OR select `rfp_01_cloud_banking.docx` from the **sample RFP** dropdown.
4. Click **Validate & Start Processing**.

---

## 7. How to Generate an AI Response

After clicking **Validate & Start Processing**:
- The app validates the file (type, size, readability, prompt-injection check).
- LangGraph runs nodes `parse_rfp` → `extract_sections` → `retrieve_past_wins` → `extract_win_themes` → `draft_response` → `validate_response` and pauses at `sales_review`.
- Open **RFP Analysis** to see the extracted sections, and **AI Draft Generator** to inspect node execution, MCP retrieval counts, and win themes.

---

## 8. How to Review and Approve a Draft

1. Click **Draft Review & Approval** in the sidebar.
2. Select your Run ID from the dropdown.
3. Review or edit the Markdown text for each section, add an optional reviewer comment, and choose `approved` (or `revision_requested` / `rejected`).
4. Click **Submit Decisions & Resume LangGraph Workflow**.
5. Once **all** sections are `approved`, the **Download DOCX**, **Download PDF**, and **Download Markdown** buttons unlock automatically.

---

## 9. How to Inspect Citations and Sources

- In **Draft Review & Approval**, every section lists its **Citations** (e.g., `[TN-WIN-001] win_01_crestline_bank_cloud.docx (PUBLIC)`).
- You can cross-check any cited document in **Past Responses Library** or **Case Studies & Capabilities**, or test retrieval directly from Terminal:
  ```bash
  python eval/test_rag.py "How does TechNova handle multi-region cloud landing zones?" --scope cloud --clearance INTERNAL
  ```

---

## 10. How to Run All Tests

Run the full automated test suite from the project root:

```bash
source .venv/bin/activate
pytest -v tests
```

**Expected Output:**
```text
======================== 31 passed, 1 warning in ~45s ========================
```

---

## 11. Troubleshooting Common Errors

| Error | Cause | Fix |
| :--- | :--- | :--- |
| `LLM Credentials: Missing (.env)` | `.env` file not created or API key blank | Copy `.env.example` to `.env` and add `GEMINI_API_KEY` or `OPENAI_API_KEY`, then restart Streamlit. |
| `503 UNAVAILABLE` / `429` from Gemini | Temporary API demand spike | Built-in exponential backoff retries automatically; wait a few seconds and retry if it persists. |
| `Export is disabled until... approved` | At least one section is still `pending` or `rejected` | Mark every section `approved` on **Draft Review & Approval** and click **Submit Decisions**. |
| `OUT_OF_SCOPE_RFP` error | E.g., uploading an SAP ERP RFP while `Team Scope` is set to `cloud` | Change `Team Scope` to `all` or the matching practice (`erp`). |
| `ModuleNotFoundError` | Virtual environment not activated | Run `source .venv/bin/activate` before `streamlit` or `pytest`. |

---

## 12. How to Know AI, RAG, MCP, and LangGraph Are Actually Working

- **AI (LLM):** Go to **Settings & Provider Configuration** and click **Test Configured LLM Provider** — it sends a live prompt to your configured model and prints the real reply.
- **RAG (ChromaDB):** Go to **Past Responses Library** or **Case Studies & Capabilities**, type a query, and observe ranked chunks with real similarity scores, `doc_id`s, and PDF page numbers.
- **MCP Server:** Check **Audit Logs** after running an RFP — you will see `MCP_EVIDENCE_RETRIEVED` events logged by `retrieve_past_wins`, or run `pytest -v tests/test_mcp_server.py` to watch the real `stdio` MCP client discover and call all 6 tools.
- **LangGraph:** Open **AI Draft Generator** to see the exact `execution_trace` (`parse_rfp → extract_sections → retrieve_past_wins → extract_win_themes → draft_response → validate_response → sales_review`) and checkpointed `interrupt()` / `resume` state.
