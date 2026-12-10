"""Page 3: RFP Analysis — Extracted Sections, Requirements, and Missing Info."""

from __future__ import annotations

import streamlit as st

from rfpilot.graph.workflow import build_rfp_workflow
from rfpilot.storage.sqlite_store import SQLiteStore


def _select_run(sql: SQLiteStore, key_prefix: str) -> tuple[str | None, dict]:
    runs = sql.list_runs(limit=50)
    if not runs:
        st.info("No RFP runs available yet. Start one on the **Upload RFP** page.")
        return None, {}

    labels = {f"{r['run_id']} | {r['rfp_filename']} ({r['status']})": r["run_id"] for r in runs}
    active = st.session_state.get("active_run_id")
    idx = list(labels.values()).index(active) if active in labels.values() else 0
    chosen = st.selectbox("Select RFP Run", list(labels.keys()), index=idx, key=f"{key_prefix}_run_sel")
    run_id = labels[chosen]
    st.session_state["active_run_id"] = run_id
    return run_id, sql.get_run(run_id) or {}


def render_rfp_analysis(sql: SQLiteStore) -> None:
    st.markdown("## RFP Analysis")
    st.caption("Extracted requirements, normalized section structure, industry/technology context, and gaps.")

    run_id, run_meta = _select_run(sql, "analysis")
    if not run_id:
        return

    # Read checkpointed LangGraph state if available
    extracted: dict = {}
    try:
        graph = build_rfp_workflow(sqlite_store=sql)
        snap = graph.get_state({"configurable": {"thread_id": run_id}})
        if snap and snap.values:
            extracted = snap.values.get("extracted_rfp") or {}
    except Exception:
        pass

    c1, c2, c3 = st.columns(3)
    c1.metric("Client", extracted.get("client_name") or run_meta.get("client_name") or "—")
    c2.metric("Industry", extracted.get("industry") or "—")
    c3.metric("Sections Extracted", len(extracted.get("sections") or []))

    if extracted.get("summary"):
        st.info(extracted["summary"])

    sections = extracted.get("sections") or []
    if sections:
        st.markdown("### Extracted Sections & Requirements")
        for sec in sections:
            with st.expander(f"{sec['section_id']}: {sec['title']}  —  `{sec['section_type']}`", expanded=True):
                reqs = sec.get("requirements") or []
                if reqs:
                    for r in reqs:
                        st.markdown(f"- {r}")
                else:
                    st.caption(sec.get("raw_excerpt", ""))

    drafts = sql.get_section_drafts(run_id)
    all_gaps = [(d["section_id"], g) for d in drafts for g in (d.get("gaps") or [])]
    st.markdown("### Identified Missing Information & Gaps")
    if all_gaps:
        for sec_id, gap in all_gaps:
            st.warning(f"**{sec_id}:** {gap}")
    else:
        st.success("No missing information gaps flagged for this run.")
