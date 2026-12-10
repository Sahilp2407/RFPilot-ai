"""Tab 4: Immutable Audit & Governance Logs."""

from __future__ import annotations

import streamlit as st

from rfpilot.storage.sqlite_store import SQLiteStore


def render_audit_tab(sql: SQLiteStore) -> None:
    st.subheader("4. Audit & Governance Logs")

    col1, col2 = st.columns(2)
    with col1:
        runs = ["ALL"] + [r["run_id"] for r in sql.list_runs(limit=50)]
        run_filter = st.selectbox("Filter by Run ID", runs)
    with col2:
        sev_filter = st.selectbox("Filter by Severity", ["ALL", "INFO", "WARN", "BLOCK"])

    logs = sql.get_audit_logs(
        run_id=None if run_filter == "ALL" else run_filter,
        severity=sev_filter,
        limit=200,
    )
    st.metric("Matching Audit Events", len(logs))
    if logs:
        st.dataframe(logs, width="stretch")
    else:
        st.info("No audit log entries match the selected filters.")
