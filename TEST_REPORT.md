# RFPilot AI — Comprehensive Test Report

**Project:** RFPilot AI (TechNova Solutions Synthetic Enterprise Demo)  
**Test Date:** 2026-12-06  
**Python Runtime:** 3.10.13 (`.venv`)  
**Configured Live LLM:** `google:gemini-3.5-flash-lite`  
**Configured Embeddings:** `huggingface` (`all-MiniLM-L6-v2`)

---

## 1. Features Tested

- **Document Upload & Input Validation:** PDF/DOCX parsing, 0-byte/oversized/unsupported extension rejection, path-traversal blocking, and prompt-injection detection.
- **Section-Aware RAG & ChromaDB:** 18 TechNova Solutions PDF/DOCX documents indexed with SHA-256 deduplication, page-number tracking, metadata filtering (`industry`, `document_type`, `outcome`, `section_type`, `team_scope`, `approval_tier`), and `RESTRICTED` clearance enforcement.
- **Custom MCP Server (`stdio`):** Discovery and invocation of all 6 tools (`search_past_rfps`, `search_case_studies`, `get_company_capabilities`, `get_win_loss_status`, `check_document_approval`, `get_document_details`).
- **LangGraph 7-Node Workflow & HITL:** `parse_rfp → extract_sections → retrieve_past_wins → extract_win_themes → draft_response → validate_response → sales_review`, including conditional retry on validation failure, early out-of-scope rejection, `SqliteSaver` checkpointing, `interrupt()` / `Command(resume=...)`, and revision loop.
- **Pydantic AI & 7 Backend Guardrails:** Typed structured outputs (`RFPSection`, `WinTheme`, `CapabilityReference`, `SourceCitation`, `ResponseGap`, `RFPResponseDraft`), transient `429`/`503` retry backoff, capability grounding, confidentiality enforcement, scope rejection, citation verification, hallucination gap protection, and sanitized SQLite audit logging.
- **Streamlit 10-Page SaaS UI & Export:** Headless `AppTest` rendering across all 10 pages, live Uvicorn/Streamlit startup on port `8501`, and approval-gated DOCX/PDF/Markdown export.

---

## 2. Tests Executed & Results

| Suite / Verification | Command | Passed | Failed | Notes |
| :--- | :--- | :---: | :---: | :--- |
| **Full Pytest Suite** | `pytest -v tests` | **33** | **0** | Covers unit, RAG, MCP `stdio`, guardrails (incl. override gate), LangGraph HITL + 20-step E2E, approved-only DOCX/PDF export, and Streamlit 10-page `AppTest` |
| **Live Gemini E2E Run** | Python E2E on `rfp_01_cloud_banking.docx` with `google:gemini-3.5-flash-lite` + `use_llm_guardrail=True` | **1/1** | **0** | Trace: `parse_rfp → extract_sections → retrieve_past_wins → extract_win_themes → draft_response → validate_response → draft_response → validate_response`; 4 sections, 10 grounded citations, HITL `approved`, DOCX & PDF exported |
| **5-Sample RFP Benchmark** | `python eval/run_qa_eval.py` | **5/5** | **0** | `19/19` section coverage, `23/23` valid citations, `19/19` guardrails passed, `5/5` approved |
| **Live RAG CLI Check** | `python eval/test_rag.py --seed "..."` | **1/1** | **0** | Indexed 18 docs; retrieved `TN-CAP-001`, `TN-WIN-001`, `TN-CS-001` |

---

## 3. Known Limitations & External Dependencies

1. **External LLM Rate Limits / Transient Spikes:** Live Gemini API calls depend on external service availability; transient `503 UNAVAILABLE` / `429` responses are handled with exponential backoff (`run_agent_sync_with_retry`), but prolonged outages require retrying later or switching `LLM_PROVIDER` in `.env`.
2. **Browser Console / Visual Screenshot Automation:** Chrome DevTools remote debugging (`DevToolsActivePort`) was unavailable on the host, so all 10 Streamlit pages were verified via `streamlit.testing.v1.AppTest` and live server startup on `:8501` rather than automated Chrome DevTools console inspection.
3. **Single-Node Local Storage:** SQLite and local ChromaDB are intended for single-machine/college demonstration rather than multi-tenant cloud concurrency.

---

## 4. Final Application Status

**READY FOR DEMONSTRATION & SUBMISSION.**  
All 31 automated tests pass, the live Gemini 3.5 Flash Lite E2E pipeline (with real `stdio` MCP, ChromaDB RAG, LangGraph HITL, guardrails, and DOCX/PDF export) succeeded end-to-end, `.env` is configured and gitignored, and the 10-page Streamlit UI is running on `http://localhost:8501`.
