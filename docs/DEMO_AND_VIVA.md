# RFPilot AI — Demo Walkthrough & Viva Questions

## Part 1: 5-Minute Live Demo Walkthrough

1. **Start the App:**
   ```bash
   source .venv/bin/activate
   streamlit run app.py
   ```
2. **Dashboard:** Point out live SQLite metrics (Total RFPs, Drafts, Pending Reviews, Approved Drafts) and Recent Activity.
3. **Source Library:** Show the 18 TechNova Solutions PDF/DOCX documents (`PUBLIC`, `INTERNAL`, `RESTRICTED`), run a semantic search as `PUBLIC` vs. `RESTRICTED`, and demonstrate that `TN-CAP-003` (`$165/hr` rate card) is hidden from `PUBLIC`/`INTERNAL` users.
4. **Upload RFP:** Select `rfp_01_cloud_banking.docx` (or upload a PDF/DOCX), set `team_scope=cloud`, `clearance=INTERNAL`, and click **Validate & Start Processing**. Show the 7 LangGraph nodes streaming live.
5. **RFP Analysis & Agent Processing:** Show extracted sections/requirements, MCP retrieval counts, synthesized win themes, and the live Mermaid topology.
6. **Response Draft Browser:** Show section-wise drafts, `[TN-*]` citations, approval tiers, and gap disclosures.
7. **Sales Review & Export:** Edit a section, show that DOCX/PDF export is **blocked** while `pending`, mark all sections `approved`, click **Submit Decisions & Resume LangGraph Workflow**, and download the generated `.docx` and `.pdf` proposal.
8. **Audit Logs & Evaluation:** Show the sanitized audit trail and the 5-RFP evaluation benchmark.

---

## Part 2: Viva Questions & Answers

1. **Q: Why use LangGraph instead of a simple sequential Python script?**  
   **A:** LangGraph provides a strongly typed `StateGraph` (`RFPState`), conditional routing (retrying `draft_response` when `validate_response` fails, or rejecting out-of-scope RFPs early), persistent SQLite checkpointing, and native `interrupt()`/`Command(resume=...)` for Human-in-the-Loop sales review.

2. **Q: What is the role of the custom MCP server?**  
   **A:** Our `MCPServer` (`mcp_server/server.py`) uses the official Python MCP SDK over `stdio` to expose 6 governed tools (`search_past_rfps`, `search_case_studies`, `get_company_capabilities`, `get_win_loss_status`, `check_document_approval`, `get_document_details`). It decouples knowledge access from the agent and enforces `team_scope` and `approval_tier` permissions at the tool boundary.

3. **Q: How do you prevent the LLM from hallucinating company capabilities or citations?**  
   **A:** Through three layers: (1) Pydantic AI typed schemas (`DraftSection`, `SourceCitation`, `CapabilityReference`, `ResponseGap`), (2) deterministic backend guardrails checking every cited `doc_id` against retrieved MCP evidence and blocking sensitive claims like `FedRAMP High`, and (3) mandatory gap reporting when evidence is missing.

4. **Q: How is confidentiality (`PUBLIC`, `INTERNAL`, `RESTRICTED`) enforced?**  
   **A:** It is enforced in backend code—not just prompts—at two points: (a) ChromaDB metadata pre-filtering (`conf_rank <= user_rank`) before any chunk reaches the LLM, and (b) post-draft citation validation (`RESTRICTED_TIER_VIOLATION`) and MCP `get_document_details` access checks.

5. **Q: Why does RFPilot AI use section-aware RAG?**  
   **A:** Standard flat chunking mixes executive summaries with pricing or security controls. Our chunker splits along heading boundaries, tags each chunk with `section_type`, and queries matching sections first (falling back safely within the same governance filter if needed).

6. **Q: How do you prevent duplicate chunks when re-indexing documents?**  
   **A:** `index_document_file` computes a SHA-256 `content_hash` over file bytes and metadata, stores it in SQLite, skips unchanged documents, and uses deterministic `chunk_id`s (`<doc_id>__chunk_<i>`) with `delete_by_doc_id` on updates.

7. **Q: Why is Human-in-the-Loop (HITL) mandatory before export?**  
   **A:** Enterprise proposals carry legal and commercial liability. `sales_review` pauses via `interrupt()`, and `export_to_docx` / `export_to_pdf` programmatically raise `PermissionError` unless every section has `review_status == "approved"`.

8. **Q: What happens if a user uploads an out-of-scope RFP or a prompt-injection file?**  
   **A:** `validate_uploaded_rfp_input` rejects malformed, oversized, unsupported, or prompt-injection inputs in `parse_rfp`, and `validate_rfp_scope` rejects out-of-scope RFPs in `extract_sections` before `retrieve_past_wins` can access sensitive KB documents.
