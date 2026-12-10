"""Page 2: Upload RFP with real backend validation and LangGraph execution."""

from __future__ import annotations

import uuid
from pathlib import Path

import streamlit as st

from rfpilot.agents.guardrails import validate_uploaded_rfp_input
from rfpilot.config import PROJECT_ROOT, get_settings
from rfpilot.graph.workflow import build_rfp_workflow
from rfpilot.schemas.governance import ConfidentialityLevel, TeamScope, UserContext
from rfpilot.storage.sqlite_store import SQLiteStore


def render_upload_rfp(sql: SQLiteStore) -> None:
    st.markdown("## Upload & Validate RFP")
    st.caption(
        "Upload a PDF or DOCX RFP, configure practice scope and clearance, validate input, and launch LangGraph."
    )

    settings = get_settings()
    if not settings.has_active_llm_credentials():
        st.warning(
            f"No active credentials detected for `LLM_PROVIDER={settings.llm_provider}`. "
            "Configure your API key in `.env` to execute live LLM drafting."
        )

    c1, c2 = st.columns(2)
    with c1:
        client_name = st.text_input("Client Organization Name (Optional Override)", placeholder="e.g., Horizon Trust Bank")
        team_scope = st.selectbox(
            "Team Scope",
            options=[t.value for t in TeamScope],
            index=0,
            help="Out-of-scope RFPs are rejected before sensitive KB retrieval.",
        )
    with c2:
        project_title = st.text_input("Project / Engagement Title (Optional)", placeholder="e.g., Core Cloud Modernization")
        clearance = st.selectbox(
            "User Clearance (Approval Tier)",
            options=[c.value for c in ConfidentialityLevel],
            index=1,
            help="PUBLIC < INTERNAL < RESTRICTED",
        )

    uploaded = st.file_uploader("Upload RFP Document (PDF or DOCX)", type=["pdf", "docx"])

    sample_dir = PROJECT_ROOT / "eval" / "sample_rfps"
    sample_files = sorted(sample_dir.glob("*.*")) if sample_dir.exists() else []
    selected_sample = st.selectbox(
        "Or select a TechNova evaluation sample RFP",
        options=["(None)"] + [f.name for f in sample_files],
    )

    if st.button("Validate & Start Processing", type="primary", width="stretch"):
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

        # Real backend input validation (Guardrail #6)
        try:
            validated_text = validate_uploaded_rfp_input(target_path)
            st.success(f"Document validated ({len(validated_text):,} characters extracted).")
        except Exception as exc:
            st.error(f"Input validation failed: {exc}")
            return

        if not settings.has_active_llm_credentials():
            st.error("Cannot start LLM agent without configured API credentials in `.env`.")
            return

        run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"
        user_ctx = UserContext(
            team_scope=TeamScope(team_scope),
            max_confidentiality=ConfidentialityLevel(clearance),
        )
        sql.create_run(
            run_id=run_id,
            rfp_filename=target_path.name,
            user_team_scope=team_scope,
            user_clearance=clearance,
            client_name=client_name.strip(),
            rfp_title=project_title.strip(),
            status="running",
        )

        graph = build_rfp_workflow(sqlite_store=sql)
        config = {"configurable": {"thread_id": run_id}}
        initial_state = {
            "run_id": run_id,
            "file_path": str(target_path),
            "rfp_filename": target_path.name,
            "user_context": user_ctx.model_dump(),
            "retry_counts": {},
            "execution_trace": [],
        }

        with st.status(f"Executing LangGraph 7-Node Agent ({run_id})...", expanded=True) as status:
            try:
                latest_state: dict = {}
                for event in graph.stream(initial_state, config=config, stream_mode="updates"):
                    for node_name, node_out in event.items():
                        st.write(f"Completed node: **{node_name}**")
                        if isinstance(node_out, dict):
                            latest_state.update(node_out)

                st.session_state["active_run_id"] = run_id
                st.session_state["last_graph_state"] = latest_state
                if latest_state.get("final_status") == "rejected_out_of_scope":
                    status.update(label=f"Rejected (Out of Scope) — {run_id}", state="error")
                    st.error(latest_state.get("error") or "RFP rejected by team-scope guardrail.")
                else:
                    status.update(
                        label=f"Run {run_id} ready at Human Sales Review!",
                        state="complete",
                    )
                    st.success(
                        f"Run `{run_id}` completed drafting and paused at **Sales Review**."
                    )
            except Exception as exc:
                sql.update_run(run_id, status="failed")
                status.update(label="Processing failed", state="error", expanded=True)
                st.exception(exc)
