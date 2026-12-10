"""Tab 1: Upload RFP & Run 7-Stage LangGraph Agent Workflow."""

from __future__ import annotations

import uuid
from pathlib import Path

import streamlit as st

from rfpilot.config import PROJECT_ROOT, get_settings
from rfpilot.graph.workflow import run_rfp_workflow
from rfpilot.schemas.governance import ConfidentialityLevel, TeamScope, UserContext
from rfpilot.storage.sqlite_store import SQLiteStore


def render_workflow_tab(sql: SQLiteStore) -> None:
    st.subheader("1. Upload RFP & Launch Response Agent")
    st.caption(
        "Workflow: Parse RFP → Extract Sections → MCP Section-Aware RAG → Win Themes → Draft → Guardrails → Human Review"
    )

    settings = get_settings()
    if not settings.has_active_llm_credentials():
        st.warning(
            f"No API key/endpoint detected for `LLM_PROVIDER={settings.llm_provider}`. "
            "Set your key in `.env` before running the live LLM workflow."
        )

    col1, col2 = st.columns(2)
    with col1:
        team_scope = st.selectbox(
            "Practice / Team Scope",
            options=[t.value for t in TeamScope],
            index=0,
            help="Restricts MCP retrieval to this practice + 'all' scope documents.",
        )
    with col2:
        clearance = st.selectbox(
            "Confidentiality Clearance",
            options=[c.value for c in ConfidentialityLevel],
            index=2,
            help="Documents above this confidentiality level are blocked at ChromaDB query time.",
        )

    uploaded = st.file_uploader(
        "Upload RFP Document (PDF or DOCX)",
        type=["pdf", "docx"],
        key="rfp_uploader",
    )

    sample_dir = PROJECT_ROOT / "eval" / "sample_rfps"
    sample_files = sorted(sample_dir.glob("*.*")) if sample_dir.exists() else []
    selected_sample = st.selectbox(
        "Or select a synthetic sample RFP for quick testing",
        options=["(None)"] + [f.name for f in sample_files],
    )

    if st.button("Run RFPilot Agent", type="primary", width="stretch"):
        target_path: Path | None = None
        if uploaded is not None:
            uploads_dir = settings.uploads_dir
            uploads_dir.mkdir(parents=True, exist_ok=True)
            target_path = uploads_dir / uploaded.name
            target_path.write_bytes(uploaded.getbuffer())
        elif selected_sample != "(None)":
            target_path = sample_dir / selected_sample

        if target_path is None:
            st.error("Please upload a PDF/DOCX file or select a sample RFP.")
            return

        if not settings.has_active_llm_credentials():
            st.error("Cannot run live LLM workflow without configured credentials in `.env`.")
            return

        run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"
        user_ctx = UserContext(
            team_scope=TeamScope(team_scope),
            max_confidentiality=ConfidentialityLevel(clearance),
        )

        with st.status(f"Running RFPilot workflow ({run_id})...", expanded=True) as status:
            st.write("Parsing document, querying MCP knowledge server, drafting & validating...")
            try:
                run_rfp_workflow(
                    run_id=run_id,
                    file_path=target_path,
                    user_context=user_ctx,
                    sqlite_store=sql,
                )
                st.session_state["active_run_id"] = run_id
                status.update(
                    label=f"Completed draft generation ({run_id}) — Ready for Human Review!",
                    state="complete",
                )
                st.success(f"Run `{run_id}` paused at Human Sales Review. Switch to the **Review & Export** tab.")
            except Exception as exc:
                status.update(label="Workflow failed", state="error")
                st.exception(exc)
