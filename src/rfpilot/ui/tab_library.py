"""Tab 3: Knowledge Library Manager (Past Wins, Losses, Case Studies, Capabilities)."""

from __future__ import annotations

import streamlit as st

from rfpilot.config import get_settings
from rfpilot.ingestion.indexer import index_document_file, index_synthetic_kb
from rfpilot.schemas.governance import ConfidentialityLevel, TeamScope
from rfpilot.storage.chroma_store import ChromaKnowledgeStore
from rfpilot.storage.sqlite_store import SQLiteStore


def render_library_tab(sql: SQLiteStore) -> None:
    st.subheader("3. Enterprise Knowledge Library (Synthetic Demo)")

    col_seed, col_count = st.columns([1, 2])
    with col_seed:
        if st.button("Seed / Re-index Synthetic KB", width="stretch"):
            with st.spinner("Indexing synthetic knowledge base into ChromaDB & SQLite..."):
                res = index_synthetic_kb(sqlite_store=sql)
            st.success(f"Indexed {len(res)} synthetic documents.")
            st.rerun()

    docs = sql.list_documents()
    with col_count:
        st.metric("Indexed Documents", len(docs))

    if docs:
        st.dataframe(
            [
                {
                    "doc_id": d["doc_id"],
                    "title": d["title"],
                    "doc_type": d["doc_type"],
                    "team_scope": d["team_scope"],
                    "confidentiality": d["confidentiality_level"],
                    "outcome": d["outcome"],
                    "chunks": d["chunk_count"],
                    "synthetic": bool(d["is_synthetic"]),
                }
                for d in docs
            ],
            width="stretch",
        )

    st.divider()
    st.markdown("### Add Document to Knowledge Library")
    with st.form("add_kb_doc"):
        up = st.file_uploader("Upload PDF, DOCX, or MD", type=["pdf", "docx", "md", "txt"])
        c1, c2, c3 = st.columns(3)
        with c1:
            doc_type = st.selectbox(
                "Document Type", ["past_win", "past_loss", "case_study", "capability"]
            )
            title = st.text_input("Document Title")
        with c2:
            team_scope = st.selectbox("Team Scope", [t.value for t in TeamScope])
            confidentiality = st.selectbox(
                "Confidentiality", [c.value for c in ConfidentialityLevel], index=1
            )
        with c3:
            outcome = st.selectbox("Outcome", ["won", "lost", "na"])
            industry = st.text_input("Industry", value="cross_industry")

        submitted = st.form_submit_button("Index Document")
        if submitted:
            if up is None or not title.strip():
                st.error("Please provide both a file and a title.")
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
                    confidentiality_level=confidentiality,
                    outcome=outcome,
                    is_synthetic=True,
                    sqlite_store=sql,
                )
                st.success(f"Indexed `{res['doc_id']}` ({res['chunk_count']} chunks).")
                st.rerun()

    if docs:
        del_id = st.selectbox("Remove Document by ID", ["(None)"] + [d["doc_id"] for d in docs])
        if del_id != "(None)" and st.button("Delete Selected Document"):
            ChromaKnowledgeStore().delete_by_doc_id(del_id)
            sql.delete_document(del_id)
            st.success(f"Deleted `{del_id}`.")
            st.rerun()
