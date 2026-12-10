"""Strongly typed LangGraph state definition for RFPilot AI."""

from __future__ import annotations

from typing import Any, TypedDict


class RFPState(TypedDict, total=False):
    """Strongly typed state maintained across all 7 LangGraph workflow nodes."""

    run_id: str
    file_path: str
    rfp_filename: str
    user_context: dict[str, Any]

    raw_text: str
    extracted_rfp: dict[str, Any]
    evidence_by_section: dict[str, dict[str, list[dict[str, Any]]]]
    win_themes_by_section: dict[str, dict[str, Any]]
    drafts_by_section: dict[str, dict[str, Any]]
    guardrails_by_section: dict[str, dict[str, Any]]

    retry_counts: dict[str, int]
    sections_needing_retry: list[str]
    sections_needing_revision: list[str]
    last_drafted_sections: list[str]
    reviewer_feedback_by_section: dict[str, str]
    missing_info_sections: list[str]

    review_decisions: dict[str, dict[str, Any]]
    final_status: str
    execution_trace: list[str]
    execution_events: list[dict[str, Any]]
    error: str | None


# Backward-compatible alias
RFPWorkflowState = RFPState
