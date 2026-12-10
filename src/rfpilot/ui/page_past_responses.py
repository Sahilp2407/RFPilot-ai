"""Page 6: Past Responses Library — Browse & Search Winning and Losing RFPs."""

from __future__ import annotations

import json

import streamlit as st

from rfpilot.schemas.governance import ConfidentialityLevel, TeamScope
from rfpilot.storage.chroma_store import ChromaKnowledgeStore
from rfpilot.storage.sqlite_store import SQLiteStore


def render_past_responses_library(sql: SQLiteStore) -> None:
    st.markdown("## Past Responses Library")
    st.caption("Browse and semantically search TechNova Solutions' synthetic winning and losing RFP responses.")

    docs = [d for d in sql.list_documents() if d["doc_type"] in {"past_win", "past_loss"}]
    wins = [d for d in docs if d["outcome"] == "won"]
    losses = [d for d in docs if d["outcome"] == "lost"]

    c1, c2, c3 = st.columns(3)
    c1.metric("Total Past RFPs", len(docs))
    c2.metric("Winning Proposals", len(wins))
    c3.metric("Losing Post-Mortems", len(losses))

    st.markdown("### Semantic Search Over Past Proposals")
    s1, s2, s3, s4 = st.columns([2.4, 1, 1, 1])
    with s1:
        query = st.text_input("Search past RFP responses", placeholder="e.g., zero-downtime cloud migration or SLA pitfalls")
    with s2:
        outcome_filter = st.selectbox("Outcome", ["all", "won", "lost"])
    with s3:
        scope_filter = st.selectbox("Team Scope", [t.value for t in TeamScope], key="past_scope")
    with s4:
        clearance_filter = st.selectbox("Clearance", [c.value for c in ConfidentialityLevel], index=1, key="past_clr")

    if query.strip():
        doc_types = (
            ["past_win"] if outcome_filter == "won"
            else ["past_loss"] if outcome_filter == "lost"
            else ["past_win", "past_loss"]
        )
        try:
            hits = ChromaKnowledgeStore().query_with_governance(
                query=query.strip(),
                max_confidentiality=clearance_filter,
                team_scope=scope_filter,
                doc_types=doc_types,
                outcome=None if outcome_filter == "all" else outcome_filter,
                top_k=4,
            )
            if hits:
                for h in hits:
                    with st.container(border=True):
                        st.markdown(
                            f"**[{h.doc_id}] {h.source_filename}** | Outcome: `{h.outcome.upper()}` | "
                            f"Section: `{h.section_type}` | Tier: `{h.approval_tier}` | Score: `{h.similarity_score}`"
                        )
                        st.caption(h.content[:350])
            else:
                st.info("No matching past RFP chunks under the selected scope and clearance.")
        except Exception as exc:
            st.error(f"Search failed: {exc}")

    st.divider()
    st.markdown("### Past Proposals Catalog")
    if docs:
        st.dataframe(
            [
                {
                    "Document ID": d["doc_id"],
                    "Title": d["title"],
                    "Outcome": d["outcome"].upper(),
                    "Industry": d["industry"],
                    "Team Scope": d["team_scope"],
                    "Approval Tier": d["approval_tier"],
                    "Technologies": ", ".join(json.loads(d.get("technologies_json") or "[]")),
                    "Chunks": d["chunk_count"],
                }
                for d in docs
            ],
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("No past RFP responses indexed yet. Seed the Knowledge Base from **Case Studies & Capabilities**.")
