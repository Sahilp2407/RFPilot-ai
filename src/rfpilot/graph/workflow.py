"""LangGraph StateGraph implementing the 7-node stateful RFP Response Drafting Agent.

Nodes:
1. parse_rfp
2. extract_sections
3. retrieve_past_wins
4. extract_win_themes
5. draft_response
6. validate_response
7. sales_review
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from rfpilot.agents.drafter import draft_section_response
from rfpilot.agents.extractor import extract_rfp_sections
from rfpilot.agents.guardrails import (
    validate_rfp_scope,
    validate_section_draft,
    validate_uploaded_rfp_input,
)
from rfpilot.agents.win_themes import synthesize_win_themes
from rfpilot.config import get_settings
from rfpilot.graph.state import RFPState
from rfpilot.ingestion.loaders import load_document_text
from rfpilot.mcp_client.client import MCPKnowledgeClient
from rfpilot.schemas.draft import DraftSection
from rfpilot.schemas.governance import AuditLogEntry, UserContext
from rfpilot.schemas.guardrails import GuardrailReport
from rfpilot.schemas.rfp import ExtractedRFP, RetrievedChunk, WinThemeSet
from rfpilot.storage.sqlite_store import SQLiteStore

logger = logging.getLogger("rfpilot.graph")
MAX_GUARDRAIL_RETRIES = 2


def _event(
    events: list[dict[str, Any]] | None,
    node: str,
    status: str,
    section_id: str = "ALL",
    detail: str = "",
) -> list[dict[str, Any]]:
    out = list(events or [])
    out.append(
        {
            "node": node,
            "section_id": section_id,
            "status": status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "detail": detail,
        }
    )
    return out


def _audit(
    sql: SQLiteStore,
    run_id: str,
    actor: str,
    action: str,
    details: dict[str, Any],
    severity: str = "INFO",
) -> None:
    sql.log_audit(
        AuditLogEntry(
            run_id=run_id,
            actor=actor,
            action=action,
            severity=severity,  # type: ignore[arg-type]
            details=details,
        )
    )


def build_rfp_workflow(
    *,
    sqlite_store: SQLiteStore | None = None,
    mcp_client: MCPKnowledgeClient | None = None,
    model: Any | None = None,
    use_llm_guardrail: bool = True,
    checkpointer: Any | None = None,
):
    """Compile the 7-node LangGraph StateGraph with checkpointing and HITL interrupt."""
    sql = sqlite_store or SQLiteStore()
    mcp = mcp_client or MCPKnowledgeClient()

    def parse_rfp(state: RFPState) -> dict[str, Any]:
        run_id = state["run_id"]
        trace = list(state.get("execution_trace") or []) + ["parse_rfp"]
        text = validate_uploaded_rfp_input(state["file_path"])
        _audit(
            sql,
            run_id,
            "parse_rfp",
            "RFP_PARSED",
            {"filename": state["rfp_filename"], "char_count": len(text)},
        )
        return {"raw_text": text, "execution_trace": trace}

    def extract_sections(state: RFPState) -> dict[str, Any]:
        run_id = state["run_id"]
        trace = list(state.get("execution_trace") or []) + ["extract_sections"]
        extracted = extract_rfp_sections(state["raw_text"], model=model)
        user_ctx = UserContext.model_validate(state["user_context"])
        scope_report = validate_rfp_scope(extracted, user_ctx)

        if not scope_report.passed:
            sql.update_run(
                run_id,
                client_name=extracted.client_name,
                rfp_title=extracted.rfp_title,
                status="rejected_out_of_scope",
            )
            _audit(
                sql,
                run_id,
                "extract_sections",
                "OUT_OF_SCOPE_RFP_REJECTED",
                {
                    "team_scope": user_ctx.team_scope.value,
                    "reason": scope_report.violations[0].reason if scope_report.violations else "Out of scope",
                },
                severity="BLOCK",
            )
            return {
                "extracted_rfp": extracted.model_dump(),
                "final_status": "rejected_out_of_scope",
                "error": scope_report.summary,
                "execution_trace": trace,
            }

        sql.update_run(
            run_id,
            client_name=extracted.client_name,
            rfp_title=extracted.rfp_title,
            status="extracting",
        )
        _audit(
            sql,
            run_id,
            "extract_sections",
            "SECTIONS_EXTRACTED",
            {
                "client_name": extracted.client_name,
                "section_count": len(extracted.sections),
            },
        )
        return {"extracted_rfp": extracted.model_dump(), "execution_trace": trace}

    def route_after_extract(state: RFPState) -> str:
        if state.get("final_status") == "rejected_out_of_scope":
            return END
        return "retrieve_past_wins"

    def retrieve_past_wins(state: RFPState) -> dict[str, Any]:
        run_id = state["run_id"]
        trace = list(state.get("execution_trace") or []) + ["retrieve_past_wins"]
        extracted = ExtractedRFP.model_validate(state["extracted_rfp"])
        user_ctx = UserContext.model_validate(state["user_context"])
        revision_targets = set(state.get("sections_needing_revision") or [])
        rev_feedback = state.get("reviewer_feedback_by_section") or {}
        evidence_by_sec: dict[str, dict[str, list[dict[str, Any]]]] = dict(
            state.get("evidence_by_section") or {}
        )

        target_sections = [
            sec for sec in extracted.sections if not revision_targets or sec.section_id in revision_targets
        ]

        if hasattr(mcp, "retrieve_all_sections_evidence"):
            batch_queries = [
                {
                    "section_id": sec.section_id,
                    "query": (
                        f"{sec.title}. {' '.join(sec.requirements[:4])} "
                        f"{rev_feedback.get(sec.section_id, '')}"
                    ).strip(),
                    "section_type": sec.section_type,
                }
                for sec in target_sections
            ]
            batch_ev = mcp.retrieve_all_sections_evidence(
                section_queries=batch_queries,
                industry=extracted.industry.lower().replace(" ", "_"),
                team_scope=user_ctx.team_scope.value,
                max_confidentiality=user_ctx.max_confidentiality.value,
            )
            for sec_id, ev in batch_ev.items():
                evidence_by_sec[sec_id] = {
                    cat: [c.model_dump() for c in chunks] for cat, chunks in ev.items()
                }
                _audit(
                    sql,
                    run_id,
                    "retrieve_past_wins",
                    "MCP_EVIDENCE_RETRIEVED",
                    {
                        "section_id": sec_id,
                        "counts": {k: len(v) for k, v in ev.items()},
                        "team_scope": user_ctx.team_scope.value,
                        "max_confidentiality": user_ctx.max_confidentiality.value,
                        "is_revision_refresh": sec_id in revision_targets,
                    },
                )
        else:
            for sec in target_sections:
                query = (
                    f"{sec.title}. {' '.join(sec.requirements[:4])} "
                    f"{rev_feedback.get(sec.section_id, '')}"
                ).strip()
                ev = mcp.retrieve_section_evidence(
                    query=query,
                    section_type=sec.section_type,
                    industry=extracted.industry.lower().replace(" ", "_"),
                    team_scope=user_ctx.team_scope.value,
                    max_confidentiality=user_ctx.max_confidentiality.value,
                )
                evidence_by_sec[sec.section_id] = {
                    cat: [c.model_dump() for c in chunks] for cat, chunks in ev.items()
                }
                _audit(
                    sql,
                    run_id,
                    "retrieve_past_wins",
                    "MCP_EVIDENCE_RETRIEVED",
                    {
                        "section_id": sec.section_id,
                        "counts": {k: len(v) for k, v in ev.items()},
                        "team_scope": user_ctx.team_scope.value,
                        "max_confidentiality": user_ctx.max_confidentiality.value,
                    },
                )
        events = _event(
            state.get("execution_events"),
            "retrieve_past_wins",
            "completed",
            section_id=",".join(revision_targets) if revision_targets else "ALL",
            detail=f"Retrieved MCP evidence for {len(target_sections)} section(s).",
        )
        return {
            "evidence_by_section": evidence_by_sec,
            "execution_trace": trace,
            "execution_events": events,
        }

    def extract_win_themes(state: RFPState) -> dict[str, Any]:
        run_id = state["run_id"]
        trace = list(state.get("execution_trace") or []) + ["extract_win_themes"]
        extracted = ExtractedRFP.model_validate(state["extracted_rfp"])
        ev_map = state["evidence_by_section"]
        revision_targets = set(state.get("sections_needing_revision") or [])
        themes_map: dict[str, dict[str, Any]] = dict(state.get("win_themes_by_section") or {})

        for sec in extracted.sections:
            if revision_targets and sec.section_id not in revision_targets:
                continue
            sec_ev = ev_map.get(sec.section_id, {})
            wins = [RetrievedChunk.model_validate(c) for c in sec_ev.get("past_wins", [])]
            losses = [RetrievedChunk.model_validate(c) for c in sec_ev.get("past_losses", [])]
            cs = [RetrievedChunk.model_validate(c) for c in sec_ev.get("case_studies", [])]

            theme_set = synthesize_win_themes(
                section=sec,
                past_wins=wins,
                past_losses=losses,
                case_studies=cs,
                model=model,
            )
            themes_map[sec.section_id] = theme_set.model_dump()

        _audit(
            sql,
            run_id,
            "extract_win_themes",
            "WIN_THEMES_SYNTHESIZED",
            {"sections": list(themes_map.keys())},
        )
        return {"win_themes_by_section": themes_map, "execution_trace": trace}

    def draft_response(state: RFPState) -> dict[str, Any]:
        run_id = state["run_id"]
        trace = list(state.get("execution_trace") or []) + ["draft_response"]
        extracted = ExtractedRFP.model_validate(state["extracted_rfp"])
        ev_map = state["evidence_by_section"]
        themes_map = state["win_themes_by_section"]
        existing_drafts = dict(state.get("drafts_by_section") or {})
        existing_guards = state.get("guardrails_by_section") or {}
        rev_feedback = state.get("reviewer_feedback_by_section") or {}

        retry_targets = set(state.get("sections_needing_retry") or [])
        revision_targets = set(state.get("sections_needing_revision") or [])
        target_ids = retry_targets | revision_targets
        drafted_ids: list[str] = []

        for sec in extracted.sections:
            if target_ids and sec.section_id not in target_ids:
                continue
            drafted_ids.append(sec.section_id)

            sec_ev_raw = ev_map.get(sec.section_id, {})
            sec_ev = {
                cat: [RetrievedChunk.model_validate(c) for c in chunks]
                for cat, chunks in sec_ev_raw.items()
            }
            win_themes = WinThemeSet.model_validate(themes_map[sec.section_id])

            feedback_parts: list[str] = []
            if sec.section_id in existing_guards:
                prev_guard = GuardrailReport.model_validate(existing_guards[sec.section_id])
                if not prev_guard.passed:
                    feedback_parts.extend(
                        f"{v.rule_name}: {v.reason}" for v in prev_guard.violations
                    )
            if sec.section_id in rev_feedback:
                feedback_parts.append(f"Reviewer edit request: {rev_feedback[sec.section_id]}")

            draft = draft_section_response(
                section=sec,
                win_themes=win_themes,
                evidence=sec_ev,
                guardrail_feedback="; ".join(feedback_parts) if feedback_parts else None,
                model=model,
            )
            existing_drafts[sec.section_id] = draft.model_dump()

        _audit(
            sql,
            run_id,
            "draft_response",
            "DRAFTS_GENERATED",
            {
                "section_count": len(existing_drafts),
                "retried": sorted(retry_targets),
                "revised": sorted(revision_targets),
            },
        )
        return {
            "drafts_by_section": existing_drafts,
            "sections_needing_retry": [],
            "sections_needing_revision": [],
            "last_drafted_sections": drafted_ids,
            "execution_trace": trace,
        }

    def validate_response(state: RFPState) -> dict[str, Any]:
        run_id = state["run_id"]
        trace = list(state.get("execution_trace") or []) + ["validate_response"]
        extracted = ExtractedRFP.model_validate(state["extracted_rfp"])
        ev_map = state["evidence_by_section"]
        drafts_map = state["drafts_by_section"]
        retries = dict(state.get("retry_counts") or {})
        guards_map: dict[str, dict[str, Any]] = dict(state.get("guardrails_by_section") or {})
        needs_retry: list[str] = []
        missing_info_sections: list[str] = list(state.get("missing_info_sections") or [])
        just_drafted = set(state.get("last_drafted_sections") or [])

        user_ctx = UserContext.model_validate(state["user_context"])
        for sec in extracted.sections:
            if just_drafted and sec.section_id not in just_drafted:
                # Preserve already-approved or untouched sections without duplicate processing
                continue
            draft = DraftSection.model_validate(drafts_map[sec.section_id])
            sec_ev = {
                cat: [RetrievedChunk.model_validate(c) for c in chunks]
                for cat, chunks in ev_map.get(sec.section_id, {}).items()
            }
            report = validate_section_draft(
                draft=draft,
                evidence=sec_ev,
                user_clearance=user_ctx.max_confidentiality.value,
                use_llm_check=use_llm_guardrail,
                model=model,
            )
            guards_map[sec.section_id] = report.model_dump()

            if draft.missing_information:
                missing_info_sections.append(sec.section_id)
                _audit(
                    sql,
                    run_id,
                    "validate_response",
                    "MISSING_INFO_DETECTED",
                    {"section_id": sec.section_id, "gaps": draft.missing_information},
                    severity="WARN",
                )

            if not report.passed:
                _audit(
                    sql,
                    run_id,
                    "validate_response",
                    "GUARDRAIL_VIOLATION",
                    {
                        "section_id": sec.section_id,
                        "violations": [v.model_dump() for v in report.violations],
                    },
                    severity="BLOCK",
                )
                if retries.get(sec.section_id, 0) < MAX_GUARDRAIL_RETRIES:
                    retries[sec.section_id] = retries.get(sec.section_id, 0) + 1
                    needs_retry.append(sec.section_id)

            sql.upsert_section_draft(
                run_id=run_id,
                section_id=sec.section_id,
                section_title=sec.title,
                section_type=sec.section_type,
                draft_markdown=draft.draft_markdown,
                citations=[c.model_dump() for c in draft.citations],
                gaps=draft.missing_information,
                confidence_score=draft.confidence_score,
                approval_tier=report.final_approval_tier.value,
                guardrail_passed=report.passed,
                guardrail_notes=[v.model_dump() for v in report.violations],
                review_status="pending",
            )

        if not needs_retry:
            sql.update_run(run_id, status="awaiting_review")

        return {
            "guardrails_by_section": guards_map,
            "retry_counts": retries,
            "sections_needing_retry": needs_retry,
            "missing_info_sections": missing_info_sections,
            "execution_trace": trace,
        }

    def route_after_validation(state: RFPState) -> str:
        if state.get("sections_needing_retry"):
            return "draft_response"
        return "sales_review"

    def sales_review(state: RFPState) -> dict[str, Any]:
        run_id = state["run_id"]
        trace = list(state.get("execution_trace") or []) + ["sales_review"]
        decisions = interrupt(
            {
                "run_id": run_id,
                "message": "Human Sales Review required before final approval. External submission is disabled.",
                "sections": list((state.get("drafts_by_section") or {}).keys()),
                "missing_info_sections": state.get("missing_info_sections") or [],
            }
        )

        revision_ids: list[str] = []
        rev_feedback: dict[str, str] = {}
        approved_count = 0
        rejected_count = 0
        total_sections = len(decisions or {})

        for sec_id, dec in (decisions or {}).items():
            status = dec.get("decision", "pending")
            comment = dec.get("comment", "")
            override_reason = dec.get("override_reason", "")
            reviewer_id = dec.get("reviewer_id", "sales_reviewer")
            if status == "revision_requested":
                revision_ids.append(sec_id)
                rev_feedback[sec_id] = comment
            elif status == "approved":
                approved_count += 1
            elif status == "rejected":
                rejected_count += 1

            sql.update_review_decision(
                run_id=run_id,
                section_id=sec_id,
                review_status=status,
                reviewer_comment=comment,
                edited_markdown=dec.get("edited_markdown"),
                reviewer_id=reviewer_id,
                override_reason=override_reason,
            )
            if override_reason.strip() and status == "approved":
                _audit(
                    sql,
                    run_id,
                    reviewer_id,
                    "GUARDRAIL_OVERRIDE_APPROVED",
                    {"section_id": sec_id, "override_reason": override_reason, "comment": comment},
                    severity="WARN",
                )
            _audit(
                sql,
                run_id,
                reviewer_id,
                f"HUMAN_REVIEW_{status.upper()}",
                {"section_id": sec_id, "comment": comment},
                severity="INFO" if status == "approved" else "WARN",
            )

        if revision_ids:
            sql.update_run(run_id, status="revising")
            events = _event(
                state.get("execution_events"),
                "sales_review",
                "revision_requested",
                section_id=",".join(revision_ids),
                detail=f"Routing {revision_ids} back to retrieve_past_wins -> draft_response.",
            )
            return {
                "review_decisions": decisions,
                "sections_needing_revision": revision_ids,
                "reviewer_feedback_by_section": rev_feedback,
                "final_status": "revising",
                "execution_trace": trace,
                "execution_events": events,
            }

        if total_sections > 0 and approved_count == total_sections:
            final_status = "approved"
        elif approved_count > 0 and rejected_count > 0:
            final_status = "partially_approved"
        else:
            final_status = "rejected"
        sql.update_run(run_id, status=final_status)
        events = _event(
            state.get("execution_events"),
            "sales_review",
            final_status,
            detail=f"Human review completed with status={final_status}.",
        )
        return {
            "review_decisions": decisions,
            "final_status": final_status,
            "execution_trace": trace,
            "execution_events": events,
        }

    def route_after_sales_review(state: RFPState) -> str:
        if state.get("sections_needing_revision"):
            return "retrieve_past_wins"
        return END

    builder = StateGraph(RFPState)
    builder.add_node("parse_rfp", parse_rfp)
    builder.add_node("extract_sections", extract_sections)
    builder.add_node("retrieve_past_wins", retrieve_past_wins)
    builder.add_node("extract_win_themes", extract_win_themes)
    builder.add_node("draft_response", draft_response)
    builder.add_node("validate_response", validate_response)
    builder.add_node("sales_review", sales_review)

    builder.add_edge(START, "parse_rfp")
    builder.add_edge("parse_rfp", "extract_sections")
    builder.add_conditional_edges(
        "extract_sections",
        route_after_extract,
        {"retrieve_past_wins": "retrieve_past_wins", END: END},
    )
    builder.add_edge("retrieve_past_wins", "extract_win_themes")
    builder.add_edge("extract_win_themes", "draft_response")
    builder.add_edge("draft_response", "validate_response")
    builder.add_conditional_edges(
        "validate_response",
        route_after_validation,
        {"draft_response": "draft_response", "sales_review": "sales_review"},
    )
    builder.add_conditional_edges(
        "sales_review",
        route_after_sales_review,
        {"retrieve_past_wins": "retrieve_past_wins", END: END},
    )

    if checkpointer is None:
        cp_path = get_settings().checkpoint_db_path
        cp_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(cp_path), check_same_thread=False)
        checkpointer = SqliteSaver(conn)

    return builder.compile(checkpointer=checkpointer)


def get_workflow_mermaid() -> str:
    """Return the live Mermaid diagram generated by LangGraph from the compiled StateGraph."""
    graph = build_rfp_workflow(checkpointer=MemorySaver())
    return graph.get_graph().draw_mermaid()


def run_rfp_workflow(
    *,
    run_id: str,
    file_path: Path | str,
    user_context: UserContext,
    sqlite_store: SQLiteStore | None = None,
    mcp_client: MCPKnowledgeClient | None = None,
    model: Any | None = None,
    use_llm_guardrail: bool = True,
    checkpointer: Any | None = None,
) -> dict[str, Any]:
    """Execute the RFP workflow up to the Human Sales Review interrupt gate."""
    sql = sqlite_store or SQLiteStore()
    path = Path(file_path)
    sql.create_run(
        run_id=run_id,
        rfp_filename=path.name,
        user_team_scope=user_context.team_scope.value,
        user_clearance=user_context.max_confidentiality.value,
        status="running",
    )
    graph = build_rfp_workflow(
        sqlite_store=sql,
        mcp_client=mcp_client,
        model=model,
        use_llm_guardrail=use_llm_guardrail,
        checkpointer=checkpointer,
    )
    config = {"configurable": {"thread_id": run_id}}
    initial_state: RFPState = {
        "run_id": run_id,
        "file_path": str(path),
        "rfp_filename": path.name,
        "user_context": user_context.model_dump(),
        "retry_counts": {},
        "execution_trace": [],
    }
    return graph.invoke(initial_state, config=config)


def resume_rfp_review(
    *,
    run_id: str,
    decisions: dict[str, dict[str, Any]],
    sqlite_store: SQLiteStore | None = None,
    mcp_client: MCPKnowledgeClient | None = None,
    model: Any | None = None,
    use_llm_guardrail: bool = True,
    checkpointer: Any | None = None,
) -> dict[str, Any]:
    """Resume a paused LangGraph workflow after Human Sales Review decisions."""
    graph = build_rfp_workflow(
        sqlite_store=sqlite_store,
        mcp_client=mcp_client,
        model=model,
        use_llm_guardrail=use_llm_guardrail,
        checkpointer=checkpointer,
    )
    config = {"configurable": {"thread_id": run_id}}
    return graph.invoke(Command(resume=decisions), config=config)
