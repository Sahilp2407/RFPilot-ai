"""Comprehensive LangGraph workflow tests: success, missing info, failed validation/retry, and HITL."""

from __future__ import annotations

import json
from pathlib import Path

from langgraph.checkpoint.memory import MemorySaver
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from eval.generate_samples import generate_all_sample_rfps
from rfpilot.graph.workflow import (
    get_workflow_mermaid,
    resume_rfp_review,
    run_rfp_workflow,
)
from rfpilot.schemas.governance import ConfidentialityLevel, TeamScope, UserContext
from rfpilot.schemas.rfp import RetrievedChunk
from rfpilot.storage.sqlite_store import SQLiteStore


class _StubMCPClient:
    """Deterministic MCP evidence stub for fast workflow unit/integration tests."""

    def retrieve_section_evidence(self, **kwargs) -> dict[str, list[RetrievedChunk]]:
        return {
            "past_wins": [
                RetrievedChunk(
                    doc_id="TN-WIN-001",
                    source_filename="win_01_crestline_bank_cloud.docx",
                    doc_type="past_win",
                    section_type=kwargs.get("section_type", "general"),
                    outcome="won",
                    approval_tier="PUBLIC",
                    content="TechNova modernized 42 core banking workloads onto AWS/Azure.",
                )
            ],
            "past_losses": [],
            "case_studies": [],
            "capabilities": [
                RetrievedChunk(
                    doc_id="TN-CAP-001",
                    source_filename="cap_01_cloud_engineering.docx",
                    doc_type="capability",
                    section_type="security_compliance",
                    approval_tier="PUBLIC",
                    content="Approved: ISO 27001 and SOC 2 Type II. Note: Does NOT claim FedRAMP High.",
                )
            ],
        }


def _make_function_model(*, inject_fedramp_on_first_draft: bool = False, include_gaps: bool = False):
    """Build a Pydantic AI FunctionModel that returns schema-valid structured outputs."""
    draft_calls = {"count": 0}

    def _respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        tool = info.output_tools[0]
        tool_name = tool.name
        schema_title = (tool.parameters_json_schema or {}).get("title", "")

        if schema_title == "ExtractedRFP":
            payload = {
                "client_name": "Horizon Trust Bank",
                "rfp_title": "Core Cloud Modernization",
                "industry": "financial_services",
                "summary": "Migrate banking apps to multi-region cloud.",
                "sections": [
                    {
                        "section_id": "SEC-01",
                        "title": "Security & Compliance",
                        "section_type": "security_compliance",
                        "requirements": ["Confirm ISO 27001 and SOC 2 Type II."],
                        "raw_excerpt": "Confirm ISO 27001 and SOC 2 Type II.",
                    }
                ],
            }
        elif schema_title == "WinThemeSet":
            payload = {
                "section_id": "SEC-01",
                "themes": [
                    {
                        "theme_title": "Automated Compliance-as-Code",
                        "rationale": "Proven in Crestline Bank [TN-WIN-001].",
                        "supporting_doc_ids": ["TN-WIN-001"],
                        "pitfall_to_avoid": None,
                    }
                ],
            }
        else:
            draft_calls["count"] += 1
            if inject_fedramp_on_first_draft and draft_calls["count"] == 1:
                md = "TechNova holds FedRAMP High authorization [TN-CAP-001]."
            else:
                md = "TechNova maintains ISO 27001 and SOC 2 Type II controls [TN-CAP-001]."

            payload = {
                "section_id": "SEC-01",
                "section_title": "Security & Compliance",
                "draft_markdown": md,
                "citations": [
                    {
                        "doc_id": "TN-CAP-001",
                        "source_filename": "cap_01_cloud_engineering.docx",
                        "doc_type": "capability",
                        "relevant_excerpt": "ISO 27001 and SOC 2 Type II",
                    }
                ],
                "missing_information": (
                    ["Custom regional SLA credit schedule not in KB."] if include_gaps else []
                ),
                "confidence_score": 0.52 if include_gaps else 0.91,
                "recommended_approval_tier": "tier_1_standard",
            }

        return ModelResponse(
            parts=[ToolCallPart(tool_name=tool_name, args=json.dumps(payload))]
        )

    return FunctionModel(_respond)


def test_graph_mermaid_visualization():
    mermaid = get_workflow_mermaid()
    for node in [
        "parse_rfp",
        "extract_sections",
        "retrieve_past_wins",
        "extract_win_themes",
        "draft_response",
        "validate_response",
        "sales_review",
    ]:
        assert node in mermaid


def test_langgraph_successful_drafting_and_approval(tmp_path: Path):
    sample_files = generate_all_sample_rfps(tmp_path / "samples")
    sql = SQLiteStore(db_path=tmp_path / "wf_ok.db")
    cp = MemorySaver()
    model = _make_function_model()

    state = run_rfp_workflow(
        run_id="RUN-OK",
        file_path=sample_files[0],
        user_context=UserContext(team_scope=TeamScope.CLOUD, max_confidentiality=ConfidentialityLevel.INTERNAL),
        sqlite_store=sql,
        mcp_client=_StubMCPClient(),  # type: ignore[arg-type]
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
    drafts = sql.get_section_drafts("RUN-OK")
    assert drafts[0]["guardrail_passed"] is True
    assert drafts[0]["citations"][0]["doc_id"] == "TN-CAP-001"

    resumed = resume_rfp_review(
        run_id="RUN-OK",
        decisions={"SEC-01": {"decision": "approved", "comment": "Approved"}},
        sqlite_store=sql,
        mcp_client=_StubMCPClient(),  # type: ignore[arg-type]
        model=model,
        use_llm_guardrail=False,
        checkpointer=cp,
    )
    assert resumed["final_status"] == "approved"
    assert "sales_review" in resumed["execution_trace"]


def test_langgraph_missing_information_escalation(tmp_path: Path):
    sample_files = generate_all_sample_rfps(tmp_path / "samples")
    sql = SQLiteStore(db_path=tmp_path / "wf_gap.db")
    cp = MemorySaver()
    model = _make_function_model(include_gaps=True)

    state = run_rfp_workflow(
        run_id="RUN-GAP",
        file_path=sample_files[0],
        user_context=UserContext(team_scope=TeamScope.CLOUD, max_confidentiality=ConfidentialityLevel.INTERNAL),
        sqlite_store=sql,
        mcp_client=_StubMCPClient(),  # type: ignore[arg-type]
        model=model,
        use_llm_guardrail=False,
        checkpointer=cp,
    )
    assert "SEC-01" in state["missing_info_sections"]
    drafts = sql.get_section_drafts("RUN-GAP")
    assert len(drafts[0]["gaps"]) == 1
    assert drafts[0]["approval_tier"] == "tier_3_executive"


def test_langgraph_failed_validation_and_retry(tmp_path: Path):
    sample_files = generate_all_sample_rfps(tmp_path / "samples")
    sql = SQLiteStore(db_path=tmp_path / "wf_retry.db")
    cp = MemorySaver()
    model = _make_function_model(inject_fedramp_on_first_draft=True)

    state = run_rfp_workflow(
        run_id="RUN-RETRY",
        file_path=sample_files[0],
        user_context=UserContext(team_scope=TeamScope.CLOUD, max_confidentiality=ConfidentialityLevel.INTERNAL),
        sqlite_store=sql,
        mcp_client=_StubMCPClient(),  # type: ignore[arg-type]
        model=model,
        use_llm_guardrail=False,
        checkpointer=cp,
    )
    # Must have looped: draft_response -> validate_response -> draft_response -> validate_response
    assert state["execution_trace"].count("draft_response") == 2
    assert state["execution_trace"].count("validate_response") == 2
    assert state["retry_counts"]["SEC-01"] == 1
    assert sql.get_section_drafts("RUN-RETRY")[0]["guardrail_passed"] is True


def test_langgraph_human_review_revision_and_rejection(tmp_path: Path):
    sample_files = generate_all_sample_rfps(tmp_path / "samples")
    sql = SQLiteStore(db_path=tmp_path / "wf_hitl.db")
    cp = MemorySaver()
    model = _make_function_model()

    run_rfp_workflow(
        run_id="RUN-HITL",
        file_path=sample_files[0],
        user_context=UserContext(team_scope=TeamScope.CLOUD, max_confidentiality=ConfidentialityLevel.INTERNAL),
        sqlite_store=sql,
        mcp_client=_StubMCPClient(),  # type: ignore[arg-type]
        model=model,
        use_llm_guardrail=False,
        checkpointer=cp,
    )

    # 1. Reviewer requests revision -> loops back to draft_response -> validate_response -> sales_review
    rev_state = resume_rfp_review(
        run_id="RUN-HITL",
        decisions={"SEC-01": {"decision": "revision_requested", "comment": "Add encryption details"}},
        sqlite_store=sql,
        mcp_client=_StubMCPClient(),  # type: ignore[arg-type]
        model=model,
        use_llm_guardrail=False,
        checkpointer=cp,
    )
    assert "__interrupt__" in rev_state
    assert rev_state["execution_trace"].count("draft_response") == 2

    # 2. Reviewer rejects -> final_status == 'rejected'
    rej_state = resume_rfp_review(
        run_id="RUN-HITL",
        decisions={"SEC-01": {"decision": "rejected", "comment": "Out of scope"}},
        sqlite_store=sql,
        mcp_client=_StubMCPClient(),  # type: ignore[arg-type]
        model=model,
        use_llm_guardrail=False,
        checkpointer=cp,
    )
    assert rej_state["final_status"] == "rejected"
    assert sql.get_run("RUN-HITL")["status"] == "rejected"
