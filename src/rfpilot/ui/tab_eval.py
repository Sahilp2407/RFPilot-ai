"""Tab 5: 5-RFP Evaluation Benchmark Viewer & Runner."""

from __future__ import annotations

import json

import streamlit as st

from rfpilot.config import PROJECT_ROOT, get_settings


def render_eval_tab() -> None:
    st.subheader("5. Evaluation Suite (5 Sample RFPs & Ground Truth)")

    gt_dir = PROJECT_ROOT / "eval" / "ground_truth"
    rfp_dir = PROJECT_ROOT / "eval" / "sample_rfps"

    gt_files = sorted(gt_dir.glob("*.json")) if gt_dir.exists() else []
    st.markdown(f"**Sample RFPs:** `{len(list(rfp_dir.glob('*.*'))) if rfp_dir.exists() else 0}` | **Ground-Truth Outlines:** `{len(gt_files)}`")

    for gt_path in gt_files:
        data = json.loads(gt_path.read_text(encoding="utf-8"))
        with st.expander(f"{data.get('rfp_id')} — {data.get('rfp_title')} ({data.get('sample_file')})"):
            st.json(data)

    st.divider()
    settings = get_settings()
    if st.button("Run Automated Evaluation (Structural + Citation + Guardrail)", width="stretch"):
        if not settings.has_active_llm_credentials():
            st.error("Configure an LLM API key in `.env` to run live LLM evaluation.")
            return
        from eval.run_eval import evaluate_all_samples

        with st.spinner("Running evaluation across 5 sample RFPs..."):
            report = evaluate_all_samples()
        st.json(report)
