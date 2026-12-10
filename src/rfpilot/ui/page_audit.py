"""Page 9: Audit Logs — Filterable Immutable Governance Trail."""

from __future__ import annotations

import streamlit as st

from rfpilot.storage.sqlite_store import SQLiteStore


def render_audit_logs(sql: SQLiteStore) -> None:
    st.markdown("## Audit & Governance Logs")
    st.caption(
        "Immutable log of uploads, MCP queries, validation outcomes, and human review actions. Secrets and full texts are never logged."
    )

    c1, c2 = st.columns(2)
    with c1:
        runs = ["ALL"] + [r["run_id"] for r in sql.list_runs(limit=100)]
        run_filter = st.selectbox("Filter by Run ID", runs)
    with c2:
        sev_filter = st.selectbox("Filter by Validation / Severity", ["ALL", "INFO", "WARN", "BLOCK"])

    logs = sql.get_audit_logs(
        run_id=None if run_filter == "ALL" else run_filter,
        severity=sev_filter,
        limit=250,
    )
    st.metric("Audit Events Displayed", len(logs))
    if logs:
        st.dataframe(
            [
                {
                    "Timestamp (UTC)": l["timestamp"][:19],
                    "Run ID": l["run_id"] or "—",
                    "User / Actor": l["actor"],
                    "Action": l["action"],
                    "Status": l["severity"],
                    "Source / Details": str(l["details"]),
                }
                for l in logs
            ],
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("No audit log entries match the selected filters.")
