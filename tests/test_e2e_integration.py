"""End-to-end integration tests: Streamlit AppTest + PDF/DOCX -> MCP -> LangGraph -> Export."""

from __future__ import annotations

import json
import os
from pathlib import Path

from langgraph.checkpoint.memory import MemorySaver
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from streamlit.testing.v1 import AppTest

from rfpilot.config import PROJECT_ROOT
from rfpilot.export.exporter import export_to_docx, export_to_pdf
from rfpilot.graph.workflow import resume_rfp_review, run_rfp_workflow
from rfpilot.ingestion.loaders import load_document_text
from rfpilot.schemas.governance import ConfidentialityLevel, TeamScope, UserContext
from rfpilot.storage.sqlite_store import SQLiteStore

os.environ.setdefault("HF_HUB_OFFLINE", "1")


def _make_grounded_e2e_model() -> FunctionModel:
    """Deterministic FunctionModel that grounds citations in the actual prompt evidence."""

    def _respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        tool = info.output_tools[0]
        schema_title = (tool.parameters_json_schema or {}).get("title", "")
        prompt_str = str(messages)

        if schema_title == "ExtractedRFP":
            is_pdf = "MetroGrid" in prompt_str
            payload = {
                "client_name": "MetroGrid Energy" if is_pdf else "Horizon Trust Bank",
                "rfp_title": "24/7 Managed SOC RFP" if is_pdf else "Core Cloud Modernization RFP",
                "industry": "energy_utilities" if is_pdf else "financial_services",
                "summary": "Enterprise modernization RFP.",
                "sections": [
                    {
                        "section_id": "SEC-01",
                        "title": "Executive Summary",
                        "section_type": "executive_summary",
                        "requirements": ["Summarize modernization value proposition."],
                        "raw_excerpt": "Executive Summary requirements.",
                    },
                    {
                        "section_id": "SEC-02",
                        "title": "Security & Compliance",
                        "section_type": "security_compliance",
                        "requirements": ["Confirm ISO 27001 and SOC 2 Type II controls."],
                        "raw_excerpt": "Confirm ISO 27001 and SOC 2 Type II.",
                    },
                ],
            }
        elif schema_title == "WinThemeSet":
            sec_id = "SEC-02" if "SEC-02" in prompt_str else "SEC-01"
            doc_id = "TN-WIN-004" if "TN-WIN-004" in prompt_str else "TN-WIN-001"
            payload = {
                "section_id": sec_id,
                "themes": [
                    {
                        "theme_title": "Verified Delivery Excellence",
                        "rationale": f"Backed by [{doc_id}].",
                        "supporting_doc_ids": [doc_id],
                        "pitfall_to_avoid": None,
                    }
                ],
            }
        else:
            sec_id = "SEC-02" if "SEC-02" in prompt_str else "SEC-01"
            # Pick a doc_id actually present in the prompt's Retrieved Evidence
            if "TN-SEC-001" in prompt_str:
                cid, fname, dtype = "TN-SEC-001", "sec_01_iso27001_soc2_controls.pdf", "security_compliance"
            elif "TN-CAP-001" in prompt_str:
                cid, fname, dtype = "TN-CAP-001", "cap_01_cloud_engineering.docx", "capability"
            elif "TN-WIN-004" in prompt_str:
                cid, fname, dtype = "TN-WIN-004", "win_04_gridpulse_managed_soc.pdf", "past_win"
            else:
                cid, fname, dtype = "TN-WIN-001", "win_01_crestline_bank_cloud.docx", "past_win"

            payload = {
                "section_id": sec_id,
                "section_title": "Security & Compliance" if sec_id == "SEC-02" else "Executive Summary",
                "draft_markdown": f"TechNova Solutions delivers verified controls [{cid}].",
                "capability_references": [],
                "citations": [
                    {
                        "doc_id": cid,
                        "source_filename": fname,
                        "doc_type": dtype,
                        "approval_tier": "PUBLIC",
                        "relevant_excerpt": "Verified TechNova evidence.",
                    }
                ],
                "response_gaps": [],
                "missing_information": [],
                "confidence_score": 0.9,
                "recommended_approval_tier": "tier_1_standard",
            }

        return ModelResponse(parts=[ToolCallPart(tool_name=tool.name, args=json.dumps(payload))])

    return FunctionModel(_respond)


def test_streamlit_all_9_pages_render_without_errors():
    at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=15)
    at.run()
    assert not at.exception

    # Navigate through all 9 pages in sidebar radio
    nav = at.sidebar.radio[0]
    for page_name in nav.options:
        nav.set_value(page_name).run()
        assert not at.exception, f"Exception on Streamlit page: {page_name}"


def test_e2e_pdf_and_docx_real_mcp_langgraph_hitl_and_export(tmp_path: Path):
    sql = SQLiteStore(db_path=tmp_path / "e2e.db")
    cp = MemorySaver()
    model = _make_grounded_e2e_model()

    cases = [
        ("E2E-DOCX", PROJECT_ROOT / "eval" / "sample_rfps" / "rfp_01_cloud_banking.docx", TeamScope.CLOUD),
        ("E2E-PDF", PROJECT_ROOT / "eval" / "sample_rfps" / "rfp_04_cyber_soc.pdf", TeamScope.CYBERSECURITY),
    ]

    for run_id, rfp_path, scope in cases:
        state = run_rfp_workflow(
            run_id=run_id,
            file_path=rfp_path,
            user_context=UserContext(team_scope=scope, max_confidentiality=ConfidentialityLevel.INTERNAL),
            sqlite_store=sql,
            model=model,
            use_llm_guardrail=False,
            checkpointer=cp,
        )
        assert "__interrupt__" in state
        assert state["execution_trace"] == [
            "parse_rfp",
            "extract_sections",
            "retrieve_past_wins",
            "extract_win_themes",
            "draft_response",
            "validate_response",
        ]

        drafts = sql.get_section_drafts(run_id)
        assert len(drafts) == 2
        assert all(d["guardrail_passed"] for d in drafts)

        # Resume human sales review with approval
        decisions = {
            d["section_id"]: {"decision": "approved", "comment": "E2E approved", "reviewer_id": "qa_lead"}
            for d in drafts
        }
        resumed = resume_rfp_review(
            run_id=run_id,
            decisions=decisions,
            sqlite_store=sql,
            model=model,
            use_llm_guardrail=False,
            checkpointer=cp,
        )
        assert resumed["final_status"] == "approved"

        run_meta = sql.get_run(run_id)
        approved_drafts = sql.get_section_drafts(run_id)
        docx_out = export_to_docx(
            run_meta=run_meta,
            section_drafts=approved_drafts,
            output_path=tmp_path / f"{run_id}.docx",
        )
        pdf_out = export_to_pdf(
            run_meta=run_meta,
            section_drafts=approved_drafts,
            output_path=tmp_path / f"{run_id}.pdf",
        )
        assert docx_out.exists() and "TechNova Solutions" in load_document_text(docx_out)
        assert pdf_out.exists() and "TechNova Solutions" in load_document_text(pdf_out)

        logs = sql.get_audit_logs(run_id=run_id)
        actions = {l["action"] for l in logs}
        assert "RFP_PARSED" in actions
        assert "MCP_EVIDENCE_RETRIEVED" in actions
        assert "HUMAN_REVIEW_APPROVED" in actions


def test_20_step_e2e_revision_approve_reject_and_partial_export(tmp_path: Path):
    """Phase 13: 20-step E2E test with revision regeneration, version history, and partial approved-only export."""
    sql = SQLiteStore(db_path=tmp_path / "e2e20.db")
    cp = MemorySaver()
    model = _make_grounded_e2e_model()
    run_id = "E2E-20STEP"

    # Steps 1-10: Upload -> Validate -> Extract -> MCP RAG -> Draft -> Guardrails -> Pause
    state = run_rfp_workflow(
        run_id=run_id,
        file_path=PROJECT_ROOT / "eval" / "sample_rfps" / "rfp_01_cloud_banking.docx",
        user_context=UserContext(team_scope=TeamScope.CLOUD, max_confidentiality=ConfidentialityLevel.INTERNAL),
        sqlite_store=sql,
        model=model,
        use_llm_guardrail=False,
        checkpointer=cp,
    )
    assert "__interrupt__" in state
    drafts_v1 = sql.get_section_drafts(run_id)
    assert len(drafts_v1) == 2

    # Step 11-12: Request revision for SEC-02 only -> re-retrieves & regenerates SEC-02 (v2)
    rev_state = resume_rfp_review(
        run_id=run_id,
        decisions={
            "SEC-01": {"decision": "approved", "comment": "Looks great", "reviewer_id": "qa_lead"},
            "SEC-02": {"decision": "revision_requested", "comment": "Add ISO 27001 details", "reviewer_id": "qa_lead"},
        },
        sqlite_store=sql,
        model=model,
        use_llm_guardrail=False,
        checkpointer=cp,
    )
    assert "__interrupt__" in rev_state
    sec1_cur = [d for d in sql.get_section_drafts(run_id) if d["section_id"] == "SEC-01"][0]
    assert sec1_cur["review_status"] == "approved"
    assert sec1_cur["version"] == 1  # SEC-01 was preserved without duplicate re-drafting
    sec2_versions = sql.get_section_versions(run_id, "SEC-02")
    assert len(sec2_versions) == 2
    assert sec2_versions[0]["version"] == 2
    # SEC-02 must NOT be auto-approved after regeneration
    sec2_cur = [d for d in sql.get_section_drafts(run_id) if d["section_id"] == "SEC-02"][0]
    assert sec2_cur["review_status"] == "pending"

    # Steps 13-15: Approve SEC-01, Reject SEC-02 -> run status becomes partially_approved
    final_state = resume_rfp_review(
        run_id=run_id,
        decisions={
            "SEC-01": {"decision": "approved", "comment": "Final approval", "reviewer_id": "qa_lead"},
            "SEC-02": {"decision": "rejected", "comment": "Missing attestation", "reviewer_id": "qa_lead"},
        },
        sqlite_store=sql,
        model=model,
        use_llm_guardrail=False,
        checkpointer=cp,
    )
    assert final_state["final_status"] == "partially_approved"
    assert sql.get_run(run_id)["status"] == "partially_approved"

    # Steps 16-20: Export approved-only sections (SEC-01 included, SEC-02 excluded)
    run_meta = sql.get_run(run_id)
    persisted_drafts = sql.get_section_drafts(run_id)
    docx_out = export_to_docx(run_meta=run_meta, section_drafts=persisted_drafts, output_path=tmp_path / "partial.docx")
    pdf_out = export_to_pdf(run_meta=run_meta, section_drafts=persisted_drafts, output_path=tmp_path / "partial.pdf")

    docx_txt = load_document_text(docx_out)
    pdf_txt = load_document_text(pdf_out)
    for txt in (docx_txt, pdf_txt):
        assert "SEC-01" in txt
        assert "SEC-02: Security & Compliance" not in txt

    hist = sql.get_review_history(run_id)
    assert len(hist) >= 3
    logs = sql.get_audit_logs(run_id=run_id)
    assert any(l["action"] == "HUMAN_REVIEW_REJECTED" for l in logs)
