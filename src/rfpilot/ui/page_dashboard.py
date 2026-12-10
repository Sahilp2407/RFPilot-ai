"""Page 1: Executive Dashboard with visual pipeline overview & live SQLite metrics."""

from __future__ import annotations

import streamlit as st

from rfpilot.storage.sqlite_store import SQLiteStore


def render_dashboard(sql: SQLiteStore) -> None:
    st.markdown("## Dashboard")
    st.caption("Live operational overview of RFPilot AI (LangGraph + MCP + ChromaDB RAG + Guardrails).")

    # Presentation-friendly 5-step visual pipeline banner
    with st.container(border=True):
        st.markdown("**How RFPilot AI Works (5-Step Guided Flow)**")
        s1, s2, s3, s4, s5 = st.columns(5)
        s1.info("**1. Upload RFP**\nPDF/DOCX + Scope & Clearance")
        s2.info("**2. Extract**\nSections & Requirements")
        s3.info("**3. MCP + RAG**\nPast Wins, Cases & Capabilities")
        s4.info("**4. Guardrails**\nCitations, Tiers & Gaps")
        s5.success("**5. Human Review**\nApprove & Export DOCX/PDF")

    runs = sql.list_runs(limit=200)
    all_drafts = [d for r in runs for d in sql.get_section_drafts(r["run_id"])]
    pending_reviews = sum(1 for d in all_drafts if d["review_status"] == "pending")
    approved_drafts = sum(1 for d in all_drafts if d["review_status"] == "approved")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total RFPs Processed", len(runs))
    c2.metric("Section Drafts Generated", len(all_drafts))
    c3.metric("Pending Reviews", pending_reviews)
    c4.metric("Approved Drafts", approved_drafts)

    st.divider()
    col_left, col_right = st.columns([1.2, 1])

    with col_left:
        st.markdown("### Processing Status")
        if runs:
            st.dataframe(
                [
                    {
                        "Run ID": r["run_id"],
                        "RFP File": r["rfp_filename"],
                        "Client": r["client_name"] or "—",
                        "Scope": r["user_team_scope"],
                        "Clearance": r["user_clearance"],
                        "Status": r["status"],
                        "Updated": r["updated_at"][:19],
                    }
                    for r in runs[:15]
                ],
                width="stretch",
                hide_index=True,
            )
        else:
            st.info("No RFP runs recorded yet. Go to **2. Upload RFP** to start your first run.")

    with col_right:
        st.markdown("### Recent Activity (Audit Trail)")
        logs = sql.get_audit_logs(limit=15)
        if logs:
            st.dataframe(
                [
                    {
                        "Time": l["timestamp"][11:19],
                        "Actor": l["actor"],
                        "Action": l["action"],
                        "Severity": l["severity"],
                    }
                    for l in logs
                ],
                width="stretch",
                hide_index=True,
            )
        else:
            st.info("No audit activity recorded yet.")
