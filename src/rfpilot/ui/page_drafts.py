"""Page 5: Response Draft Browser — Section-wise Drafts, Citations, Tiers & Gaps."""

from __future__ import annotations

import streamlit as st

from rfpilot.storage.sqlite_store import SQLiteStore
from rfpilot.ui.page_analysis import _select_run


def render_draft_browser(sql: SQLiteStore) -> None:
    st.markdown("## Response Draft Browser")
    st.caption("Inspect generated drafts section by section with source citations, approval tiers, and gaps.")

    run_id, run_meta = _select_run(sql, "browser")
    if not run_id:
        return

    drafts = sql.get_section_drafts(run_id)
    if not drafts:
        st.info("No drafted sections found for this run yet.")
        return

    for sec in drafts:
        grounded_label = "Grounded" if sec["guardrail_passed"] else "Needs Review"
        with st.container(border=True):
            h1, h2, h3, h4 = st.columns([3, 1, 1, 1])
            h1.markdown(f"### {sec['section_id']}: {sec['section_title']}")
            h2.metric("Approval Tier", sec["approval_tier"])
            h3.metric("Validation", grounded_label)
            h4.metric("Review Status", sec["review_status"].upper())

            st.markdown(sec["draft_markdown"])

            c_left, c_right = st.columns(2)
            with c_left:
                st.markdown("**Supporting Source Citations**")
                if sec["citations"]:
                    for c in sec["citations"]:
                        tier = c.get("approval_tier", "INTERNAL")
                        st.markdown(
                            f"- **[{c.get('doc_id')}]** `{c.get('source_filename')}` "
                            f"(`{c.get('doc_type')}`, `{tier}`): {c.get('relevant_excerpt', '')}"
                        )
                else:
                    st.caption("No citations attached.")

            with c_right:
                st.markdown("**Missing Information & Gaps**")
                if sec["gaps"]:
                    for g in sec["gaps"]:
                        st.warning(g)
                else:
                    st.success("No gaps identified.")
