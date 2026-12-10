"""Tab 2: Human Sales Review (HITL) & Proposal Export."""

from __future__ import annotations

import streamlit as st

from rfpilot.config import get_settings
from rfpilot.export.exporter import export_to_docx, export_to_markdown
from rfpilot.graph.workflow import resume_rfp_review
from rfpilot.storage.sqlite_store import SQLiteStore


def render_review_tab(sql: SQLiteStore) -> None:
    st.subheader("2. Human Sales Review & Document Export")

    runs = sql.list_runs(limit=30)
    if not runs:
        st.info("No RFP runs yet. Upload and run an RFP in the first tab.")
        return

    run_labels = {
        f"{r['run_id']} | {r['rfp_filename']} ({r['status']})": r["run_id"] for r in runs
    }
    default_idx = 0
    active = st.session_state.get("active_run_id")
    if active:
        for i, rid in enumerate(run_labels.values()):
            if rid == active:
                default_idx = i
                break

    selected_label = st.selectbox("Select RFP Run", list(run_labels.keys()), index=default_idx)
    run_id = run_labels[selected_label]
    run_meta = sql.get_run(run_id) or {}
    drafts = sql.get_section_drafts(run_id)

    if not drafts:
        st.warning("No section drafts recorded for this run yet.")
        return

    st.markdown(
        f"**Client:** {run_meta.get('client_name') or 'N/A'} | "
        f"**Scope:** `{run_meta.get('user_team_scope')}` | "
        f"**Clearance:** `{run_meta.get('user_clearance')}` | "
        f"**Status:** `{run_meta.get('status')}`"
    )

    decisions: dict[str, dict] = {}
    for sec in drafts:
        sec_id = sec["section_id"]
        guard_badge = "PASS" if sec["guardrail_passed"] else "BLOCKED/WARN"
        header = (
            f"{sec_id}: {sec['section_title']} — "
            f"[{sec['approval_tier']}] | Guardrail: {guard_badge} | Review: {sec['review_status']}"
        )
        with st.expander(header, expanded=(sec["review_status"] != "approved")):
            edited_md = st.text_area(
                "Draft Response (Editable)",
                value=sec["draft_markdown"],
                height=220,
                key=f"md_{run_id}_{sec_id}",
            )

            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown("**Grounded Citations**")
                if sec["citations"]:
                    for c in sec["citations"]:
                        st.markdown(
                            f"- **[{c.get('doc_id')}]** `{c.get('source_filename')}` ({c.get('doc_type')})"
                        )
                else:
                    st.caption("No citations.")
            with col_b:
                st.markdown("**Identified Gaps / Missing Info**")
                if sec["gaps"]:
                    for g in sec["gaps"]:
                        st.warning(g)
                else:
                    st.caption("No gaps flagged.")

            if sec["guardrail_notes"]:
                st.markdown("**Guardrail Notes**")
                for note in sec["guardrail_notes"]:
                    st.error(f"{note.get('rule_name')}: {note.get('reason')}")

            c1, c2 = st.columns([1, 2])
            with c1:
                choice = st.radio(
                    "Decision",
                    options=["approved", "revision_requested", "rejected"],
                    index=0 if sec["review_status"] == "approved" else 0,
                    key=f"dec_{run_id}_{sec_id}",
                )
            with c2:
                comment = st.text_input(
                    "Reviewer Comment",
                    value=sec.get("reviewer_comment", ""),
                    key=f"cmt_{run_id}_{sec_id}",
                )

            decisions[sec_id] = {
                "decision": choice,
                "comment": comment,
                "edited_markdown": edited_md,
                "reviewer_id": "sales_reviewer",
            }

    if st.button("Submit Human Review Decisions", type="primary"):
        try:
            resume_rfp_review(run_id=run_id, decisions=decisions, sqlite_store=sql)
            st.success("Review decisions saved and LangGraph workflow resumed!")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not resume graph (updating SQLite directly): {exc}")
            for sec_id, dec in decisions.items():
                sql.update_review_decision(
                    run_id=run_id,
                    section_id=sec_id,
                    review_status=dec["decision"],
                    reviewer_comment=dec["comment"],
                    edited_markdown=dec["edited_markdown"],
                )
            st.rerun()

    st.divider()
    st.markdown("### Export Approved Proposal")
    refreshed = sql.get_section_drafts(run_id)
    all_approved = all(s["review_status"] == "approved" for s in refreshed)
    if not all_approved:
        st.info("All sections must be marked **approved** before export is unlocked.")
        return

    exports_dir = get_settings().exports_dir
    docx_path = export_to_docx(
        run_meta=run_meta,
        section_drafts=refreshed,
        output_path=exports_dir / f"{run_id}_proposal.docx",
    )
    md_path = export_to_markdown(
        run_meta=run_meta,
        section_drafts=refreshed,
        output_path=exports_dir / f"{run_id}_proposal.md",
    )

    dl1, dl2 = st.columns(2)
    with dl1:
        st.download_button(
            "Download DOCX Proposal",
            data=docx_path.read_bytes(),
            file_name=docx_path.name,
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            width="stretch",
        )
    with dl2:
        st.download_button(
            "Download Markdown Proposal",
            data=md_path.read_text(encoding="utf-8"),
            file_name=md_path.name,
            mime="text/markdown",
            width="stretch",
        )
