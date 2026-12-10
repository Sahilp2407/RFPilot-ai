"""Page 6: Source Library — Browse, Search & Manage TechNova Solutions KB."""

from __future__ import annotations

import json

import streamlit as st

from rfpilot.config import get_settings
from rfpilot.ingestion.indexer import index_document_file, index_synthetic_kb
from rfpilot.schemas.governance import ConfidentialityLevel, TeamScope
from rfpilot.storage.chroma_store import ChromaKnowledgeStore
from rfpilot.storage.sqlite_store import SQLiteStore


def render_source_library(sql: SQLiteStore) -> None:
    st.markdown("## Source Library (TechNova Solutions Synthetic KB)")
    st.caption("Browse past wins/losses, search case studies & capabilities, and enforce approval-tier filters.")

    c_sync, c_stat1, c_stat2 = st.columns([1.2, 1, 1])
    with c_sync:
        if st.button("Seed / Sync TechNova KB", width="stretch"):
            with st.spinner("Syncing TechNova synthetic PDF/DOCX library into ChromaDB..."):
                res = index_synthetic_kb(sqlite_store=sql)
                indexed = sum(1 for r in res if r.get("status") == "indexed")
                skipped = sum(1 for r in res if r.get("status") == "skipped_duplicate")
            st.success(f"Sync complete: {indexed} indexed, {skipped} unchanged (deduplicated).")
            st.rerun()

    docs = sql.list_documents()
    c_stat1.metric("Total KB Documents", len(docs))
    c_stat2.metric("Winning Proposals", sum(1 for d in docs if d["outcome"] == "won"))

    # Semantic search over library respecting clearance & scope
    st.markdown("### Semantic Search (RAG Retrieval Preview)")
    s1, s2, s3, s4 = st.columns([2.5, 1, 1, 1])
    with s1:
        query = st.text_input("Search query", placeholder="e.g., multi-region Kubernetes landing zone or HIPAA lakehouse")
    with s2:
        doc_filter = st.selectbox("Type", ["all", "past_win", "past_loss", "case_study", "capability", "security_compliance"])
    with s3:
        scope_filter = st.selectbox("Team Scope", [t.value for t in TeamScope], key="lib_scope")
    with s4:
        clearance_filter = st.selectbox("Clearance", [c.value for c in ConfidentialityLevel], index=1, key="lib_clr")

    if query.strip():
        try:
            hits = ChromaKnowledgeStore().query_with_governance(
                query=query.strip(),
                max_confidentiality=clearance_filter,
                team_scope=scope_filter,
                doc_types=None if doc_filter == "all" else [doc_filter],
                top_k=4,
            )
            if hits:
                for h in hits:
                    with st.container(border=True):
                        st.markdown(
                            f"**[{h.doc_id}] {h.source_filename}** | Type: `{h.doc_type}` | "
                            f"Tier: `{h.approval_tier}` | Outcome: `{h.outcome}` | "
                            f"Page: `{h.page_number}` | Score: `{h.similarity_score}`"
                        )
                        st.caption(h.content[:350])
            else:
                st.info("No matching chunks under the selected scope and clearance.")
        except Exception as exc:
            st.error(f"Search failed: {exc}")

    st.divider()
    st.markdown("### Document Catalog")
    if docs:
        st.dataframe(
            [
                {
                    "ID": d["doc_id"],
                    "Title": d["title"],
                    "Type": d["doc_type"],
                    "Industry": d["industry"],
                    "Outcome": d["outcome"],
                    "Approval Tier": d["approval_tier"],
                    "Team Scope": d["team_scope"],
                    "Technologies": ", ".join(json.loads(d.get("technologies_json") or "[]")),
                    "Chunks": d["chunk_count"],
                }
                for d in docs
            ],
            width="stretch",
            hide_index=True,
        )

    with st.expander("Add New Document to Source Library"):
        with st.form("add_kb_doc_form"):
            up = st.file_uploader("Upload PDF, DOCX, or MD", type=["pdf", "docx", "md", "txt"])
            f1, f2, f3 = st.columns(3)
            with f1:
                doc_type = st.selectbox("Document Type", ["past_win", "past_loss", "case_study", "capability", "security_compliance"])
                title = st.text_input("Document Title")
            with f2:
                team_scope = st.selectbox("Team Scope", [t.value for t in TeamScope], key="add_scope")
                tier = st.selectbox("Approval Tier", [c.value for c in ConfidentialityLevel], index=1, key="add_tier")
            with f3:
                outcome = st.selectbox("Outcome", ["won", "lost", "na"])
                industry = st.text_input("Industry", value="cross_industry")

            if st.form_submit_button("Index Document"):
                if up is None or not title.strip():
                    st.error("Provide both a file and a title.")
                else:
                    dest = get_settings().uploads_dir / f"kb_{up.name}"
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(up.getbuffer())
                    res = index_document_file(
                        file_path=dest,
                        doc_type=doc_type,
                        title=title.strip(),
                        industry=industry.strip() or "cross_industry",
                        team_scope=team_scope,
                        confidentiality_level=tier,
                        outcome=outcome,
                        approval_tier=tier,
                        is_synthetic=True,
                        sqlite_store=sql,
                    )
                    st.success(f"Indexed `{res['doc_id']}` ({res['chunk_count']} chunks).")
                    st.rerun()
