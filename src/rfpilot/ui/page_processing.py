"""Page 4: Agent Processing — Real LangGraph Node Trace, Retrieval & Win Themes."""

from __future__ import annotations

import streamlit as st

from rfpilot.graph.workflow import build_rfp_workflow, get_workflow_mermaid
from rfpilot.storage.sqlite_store import SQLiteStore
from rfpilot.ui.page_analysis import _select_run

NODES = [
    "parse_rfp",
    "extract_sections",
    "retrieve_past_wins",
    "extract_win_themes",
    "draft_response",
    "validate_response",
    "sales_review",
]


def render_agent_processing(sql: SQLiteStore) -> None:
    st.markdown("## Agent Processing & Orchestration")
    st.caption("Live LangGraph execution path, MCP retrieval counts, win-theme synthesis, and warnings.")

    run_id, run_meta = _select_run(sql, "proc")
    if not run_id:
        return

    state_vals: dict = {}
    try:
        graph = build_rfp_workflow(sqlite_store=sql)
        snap = graph.get_state({"configurable": {"thread_id": run_id}})
        if snap and snap.values:
            state_vals = dict(snap.values)
    except Exception as exc:
        st.warning(f"Could not read checkpoint state: {exc}")

    trace: list[str] = state_vals.get("execution_trace") or []
    st.markdown("### LangGraph Node Execution Status")
    cols = st.columns(len(NODES))
    for i, node in enumerate(NODES):
        count = trace.count(node)
        with cols[i]:
            if count > 0:
                st.success(f"**{node}**\n\nRuns: {count}")
            elif run_meta.get("status") == "awaiting_review" and node == "sales_review":
                st.info(f"**{node}**\n\nPaused (HITL)")
            else:
                st.caption(f"{node}\n\nPending")

    if trace:
        st.code(" → ".join(trace), language="text")

    events = state_vals.get("execution_events") or []
    if events:
        st.markdown("### Detailed Node Execution History")
        st.dataframe(events, width="stretch", hide_index=True)

    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("### MCP Retrieval Summary")
        ev_map = state_vals.get("evidence_by_section") or {}
        if ev_map:
            rows = [
                {
                    "Section": sec_id,
                    "Past Wins": len(cats.get("past_wins", [])),
                    "Past Losses": len(cats.get("past_losses", [])),
                    "Case Studies": len(cats.get("case_studies", [])),
                    "Capabilities": len(cats.get("capabilities", [])),
                }
                for sec_id, cats in ev_map.items()
            ]
            st.dataframe(rows, width="stretch", hide_index=True)
        else:
            st.caption("No retrieval data recorded for this run.")

    with col_b:
        st.markdown("### Extracted Win Themes")
        themes_map = state_vals.get("win_themes_by_section") or {}
        if themes_map:
            for sec_id, tset in themes_map.items():
                for t in tset.get("themes", []):
                    st.markdown(f"- **{sec_id} — {t['theme_title']}**: {t['rationale']}")
        else:
            st.caption("No win themes synthesized yet.")

    st.markdown("### Warnings & Errors")
    logs = [
        l
        for l in sql.get_audit_logs(run_id=run_id, limit=100)
        if l["severity"] in {"WARN", "BLOCK"}
    ]
    if logs:
        st.dataframe(
            [
                {"Time": l["timestamp"][:19], "Actor": l["actor"], "Action": l["action"], "Severity": l["severity"], "Details": str(l["details"])}
                for l in logs
            ],
            width="stretch",
            hide_index=True,
        )
    else:
        st.success("No warnings or blocking errors recorded for this run.")

    with st.expander("View Live LangGraph Mermaid Topology"):
        st.code(get_workflow_mermaid(), language="mermaid")
