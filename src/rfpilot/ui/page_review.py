"""Page 5: Human Sales Review, Clickable Citations, Guardrail Classification & Approved Export."""

from __future__ import annotations

import json
import logging
from typing import Any

import streamlit as st

from rfpilot.config import get_settings
from rfpilot.export.exporter import (
    export_to_docx,
    export_to_markdown,
    export_to_pdf,
    get_export_summary,
)
from rfpilot.graph.workflow import resume_rfp_review
from rfpilot.ingestion.loaders import load_document_text
from rfpilot.schemas.governance import AuditLogEntry, can_user_access_tier
from rfpilot.storage.sqlite_store import SQLiteStore
from rfpilot.ui.page_analysis import _select_run

logger = logging.getLogger("rfpilot.ui.review")


def _render_clean_proposal_markdown(raw_text: str) -> str:
    """Ensure raw JSON or dict strings are never shown directly to the reviewer."""
    stripped = (raw_text or "").strip()
    if not stripped:
        return "_No response text generated._"
    if stripped.startswith("{") and stripped.endswith("}"):
        try:
            obj = json.loads(stripped)
            if isinstance(obj, dict):
                return str(obj.get("draft_markdown") or obj.get("response") or obj.get("text") or stripped)
        except Exception as exc:
            logger.warning("Structured draft JSON parse fallback: %s", exc)
    return stripped


def _classify_guardrail_findings(sec: dict[str, Any]) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """Classify findings into Critical, Warning, and Information (missing info)."""
    notes = sec.get("guardrail_notes") or []
    gaps = sec.get("gaps") or []
    critical = [n for n in notes if n.get("severity", "blocking") == "blocking"]
    warnings = [n for n in notes if n.get("severity") != "blocking"]

    if critical and not sec.get("override_approved", False):
        status = "Critical"
    elif warnings or (critical and sec.get("override_approved", False)):
        status = "Warning"
    elif gaps:
        status = "Information"
    else:
        status = "Clean"
    return status, critical, warnings, gaps


def render_sales_review(sql: SQLiteStore) -> None:
    st.markdown("## Draft Review & Approval")
    st.caption(
        "Explicitly review every section, inspect clickable citations and classified guardrail findings, "
        "request targeted revisions, and export only approved sections."
    )

    run_id, run_meta = _select_run(sql, "review")
    if not run_id:
        return

    drafts = sql.get_section_drafts(run_id)
    if not drafts:
        st.info("No section drafts recorded for this run yet.")
        return

    user_clearance = str(run_meta.get("user_clearance") or "INTERNAL")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Client", run_meta.get("client_name") or "—")
    m2.metric("Team Scope", run_meta.get("user_team_scope") or "all")
    m3.metric("Clearance", user_clearance)
    m4.metric("Run Status", run_meta.get("status") or "pending")

    reviewer_id = st.text_input("Reviewer Identity", value="sales_reviewer", key=f"rev_user_{run_id}")

    decisions: dict[str, dict[str, Any]] = {}
    for sec in drafts:
        sec_id = sec["section_id"]
        g_level, critical_notes, warn_notes, gaps = _classify_guardrail_findings(sec)
        version = sec.get("version", 1)

        with st.container(border=True):
            validation_label = "PASS" if sec.get("guardrail_passed") else "FAIL"
            h1, h2, h3, h4, h5 = st.columns([2.4, 1, 1, 1, 1])
            h1.markdown(f"#### {sec_id}: {sec['section_title']} (`v{version}`)")
            h2.metric("Tier", sec["approval_tier"])
            h3.metric("Validation", validation_label)
            h4.metric("Guardrail", g_level)
            h5.metric("Human Review", sec["review_status"].upper())

            clean_md = _render_clean_proposal_markdown(sec["draft_markdown"])
            st.markdown(clean_md)

            edit_mode = st.checkbox("Edit Response Text", key=f"edit_chk_{run_id}_{sec_id}")
            edited_md = sec["draft_markdown"]
            if edit_mode:
                edited_md = st.text_area(
                    "Editable Proposal Markdown",
                    value=clean_md,
                    height=180,
                    key=f"rev_md_{run_id}_{sec_id}",
                )

            col_c, col_g = st.columns([1, 1])
            with col_c:
                st.markdown("**Citations & Source Verification**")
                cits = sec.get("citations") or []
                if not cits:
                    st.info("No supporting source found.")
                else:
                    for idx, c in enumerate(cits, start=1):
                        did = c.get("doc_id", "unknown")
                        doc_rec = sql.get_document(did)
                        doc_title = doc_rec["title"] if doc_rec else c.get("source_filename", did)
                        tier = str(c.get("approval_tier") or (doc_rec["approval_tier"] if doc_rec else "INTERNAL"))
                        src_rel = (doc_rec.get("source_file") if doc_rec else "") or ""
                        src_path = (get_settings().synthetic_kb_dir / src_rel) if src_rel else None
                        authorized = bool(doc_rec and can_user_access_tier(user_clearance, tier))

                        if authorized and src_path and src_path.exists():
                            link_md = f"[{doc_title}](file://{src_path.as_posix()})"
                        else:
                            link_md = f"**{doc_title}**"

                        st.markdown(
                            f"{idx}. {link_md} (`{did}` | `{tier}`)\n"
                            f"   - Source: `{c.get('source_filename')}` | Page: `{c.get('page_number', 'N/A')}`\n"
                            f"   - Retrieved Excerpt: _{c.get('relevant_excerpt', 'N/A')}_"
                        )
                        if authorized and src_path and src_path.exists():
                            with st.expander(f"Inspect Retrieved Content ({did})"):
                                st.text(load_document_text(src_path)[:1800])

            with col_g:
                st.markdown("**Guardrail Findings**")
                if not critical_notes and not warn_notes:
                    st.success("No unsupported claims or policy violations detected.")
                else:
                    st.caption("Guardrail warnings are risk flags and are NOT treated as approved facts.")
                for n in critical_notes:
                    st.error(
                        f"**[CRITICAL] {n.get('rule_name')}**\n\n"
                        f"- **Unsupported / Blocked Claim:** `{n.get('claim_text')}`\n"
                        f"- **Reason:** {n.get('reason')}"
                    )
                for n in warn_notes:
                    st.warning(
                        f"**[WARNING] {n.get('rule_name')}**\n\n"
                        f"- **Detail:** {n.get('reason')}"
                    )

                st.markdown("**Missing Information (Information)**")
                if not gaps:
                    st.caption("No missing information gaps flagged.")
                else:
                    for g in gaps:
                        st.info(f"**[INFORMATION — Gap]:** {g}")

            d1, d2 = st.columns([1, 2])
            with d1:
                opts = ["approved", "revision_requested", "rejected"]
                cur = sec["review_status"]
                # Restore saved decision ONLY for this exact (run_id, sec_id, version); new/pending starts as None
                cur_idx = opts.index(cur) if cur in opts else None
                choice = st.radio(
                    "Decision (Required)",
                    options=opts,
                    index=cur_idx,
                    key=f"rev_dec_{run_id}_{sec_id}_v{version}",
                )
            with d2:
                comment = st.text_input(
                    "Reviewer Comment (Mandatory for Revision / Rejection)",
                    value=sec.get("reviewer_comment", ""),
                    key=f"rev_cmt_{run_id}_{sec_id}_v{version}",
                )

            override_reason = ""
            if g_level == "Critical" and choice == "approved":
                st.warning(
                    f"Section `{sec_id}` failed a Critical guardrail. "
                    "Provide an explicit Override Reason to proceed."
                )
                override_reason = st.text_input(
                    "Mandatory Guardrail Override Reason",
                    key=f"ovr_{run_id}_{sec_id}",
                )

            with st.expander(f"Version History ({sec_id})"):
                for v in sql.get_section_versions(run_id, sec_id):
                    st.caption(f"v{v['version']} — {v['created_at'][:19]} | Guardrail Passed: {v['guardrail_passed']}")
                    st.text(v["draft_markdown"][:350])

            decisions[sec_id] = {
                "decision": choice,
                "comment": comment,
                "edited_markdown": edited_md if edit_mode else None,
                "reviewer_id": reviewer_id.strip() or "sales_reviewer",
                "override_reason": override_reason.strip(),
            }

    if st.button("Submit Review Decisions & Resume LangGraph", type="primary", width="stretch"):
        # 1. Require an explicit decision for every section
        missing_dec = [sid for sid, d in decisions.items() if d["decision"] not in {"approved", "revision_requested", "rejected"}]
        if missing_dec:
            st.error(f"Please select an explicit review decision for all sections: {', '.join(missing_dec)}")
            return

        # 2. Enforce mandatory comments for revision_requested or rejected
        missing_cmt = [
            sid
            for sid, d in decisions.items()
            if d["decision"] in {"revision_requested", "rejected"} and not d["comment"].strip()
        ]
        if missing_cmt:
            st.error(f"Reviewer comment is mandatory for Revision Requested / Rejected sections: {', '.join(missing_cmt)}")
            return

        # 3. Enforce critical guardrail override reason
        for sid, dec in decisions.items():
            sec_obj = next(s for s in drafts if s["section_id"] == sid)
            if dec["decision"] == "approved" and not sec_obj["guardrail_passed"] and not dec["override_reason"]:
                st.error(f"Cannot approve `{sid}`: critical guardrail failure requires an Override Reason.")
                return

        with st.spinner("Saving review decisions and resuming LangGraph workflow..."):
            try:
                resumed = resume_rfp_review(run_id=run_id, decisions=decisions, sqlite_store=sql)
                st.success(f"Decisions persisted and LangGraph resumed! Status: `{resumed.get('final_status')}`")
                st.rerun()
            except Exception as exc:
                st.warning(f"Resuming via SQLite persistence ({exc})")
                try:
                    for sid, dec in decisions.items():
                        sql.update_review_decision(
                            run_id=run_id,
                            section_id=sid,
                            review_status=dec["decision"],
                            reviewer_comment=dec["comment"],
                            edited_markdown=dec["edited_markdown"],
                            reviewer_id=dec["reviewer_id"],
                            override_reason=dec["override_reason"],
                        )
                    all_decs = [d["decision"] for d in decisions.values()]
                    if any(d == "revision_requested" for d in all_decs):
                        new_status = "revising"
                    elif all(d == "approved" for d in all_decs):
                        new_status = "approved"
                    elif any(d == "approved" for d in all_decs):
                        new_status = "partially_approved"
                    else:
                        new_status = "rejected"
                    sql.update_run(run_id, status=new_status)
                    st.success(f"Review decisions saved. Run status updated to `{new_status}`.")
                    st.rerun()
                except Exception as inner_exc:
                    st.error(f"Failed to persist review decisions: {inner_exc}")

    with st.expander("Persisted Review Decision History"):
        hist = sql.get_review_history(run_id)
        if hist:
            st.dataframe(hist, width="stretch", hide_index=True)
        else:
            st.caption("No review decisions recorded yet.")

    st.divider()
    st.markdown("### Export Approved Proposal (DOCX & PDF)")
    refreshed = sql.get_section_drafts(run_id)
    summary = get_export_summary(refreshed)

    e1, e2, e3, e4, e5 = st.columns(5)
    e1.metric("Total Sections", summary["total_sections"])
    e2.metric("Approved (Eligible)", summary["approved_count"])
    e3.metric("Excluded", summary["excluded_count"])
    e4.metric("Revision Requested", len(summary["revision_requested_ids"]))
    e5.metric("Rejected", len(summary["rejected_ids"]))

    if summary["pending_ids"] or summary["revision_requested_ids"]:
        st.info(
            "Export is locked until all pending/revision-requested sections are resolved: "
            f"{', '.join(summary['pending_ids'] + summary['revision_requested_ids'])}"
        )
        return

    if summary["approved_count"] == 0:
        st.info("Export is disabled: at least one section must be explicitly approved.")
        return

    exports_dir = get_settings().exports_dir
    try:
        docx_path = export_to_docx(
            run_meta=run_meta,
            section_drafts=refreshed,
            output_path=exports_dir / f"{run_id}_proposal.docx",
        )
        pdf_path = export_to_pdf(
            run_meta=run_meta,
            section_drafts=refreshed,
            output_path=exports_dir / f"{run_id}_proposal.pdf",
        )
        md_path = export_to_markdown(
            run_meta=run_meta,
            section_drafts=refreshed,
            output_path=exports_dir / f"{run_id}_proposal.md",
        )
        sql.log_audit(
            AuditLogEntry(
                run_id=run_id,
                actor=reviewer_id.strip() or "sales_reviewer",
                action="EXPORT_GENERATED",
                severity="INFO",
                details={
                    "approved_sections": [s["section_id"] for s in summary["eligible_sections"]],
                    "excluded_sections": summary["excluded_ids"],
                },
            )
        )
        st.success(
            f"Export validated ({summary['approved_count']} approved section(s) included; "
            f"{summary['excluded_count']} excluded)."
        )
        dl1, dl2, dl3 = st.columns(3)
        dl1.download_button(
            "Download DOCX Proposal",
            data=docx_path.read_bytes(),
            file_name=docx_path.name,
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            width="stretch",
        )
        dl2.download_button(
            "Download PDF Proposal",
            data=pdf_path.read_bytes(),
            file_name=pdf_path.name,
            mime="application/pdf",
            width="stretch",
        )
        dl3.download_button(
            "Download Markdown",
            data=md_path.read_text(encoding="utf-8"),
            file_name=md_path.name,
            mime="text/markdown",
            width="stretch",
        )
    except Exception as exc:
        st.error(f"Export failed: {exc}")
