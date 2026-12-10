"""Page 8: Evaluation — 5 Sample RFP Benchmark & Guardrail Verification."""

from __future__ import annotations

import json
import subprocess
import sys

import streamlit as st

from rfpilot.config import PROJECT_ROOT, get_settings


def render_evaluation() -> None:
    st.markdown("## Evaluation & Guardrail Benchmarks")
    st.caption("Evaluate structural coverage, citation validity, and backend guardrails on the 5 sample RFPs.")

    gt_dir = PROJECT_ROOT / "eval" / "ground_truth"
    rfp_dir = PROJECT_ROOT / "eval" / "sample_rfps"
    gt_files = sorted(gt_dir.glob("*.json")) if gt_dir.exists() else []

    c1, c2 = st.columns(2)
    c1.metric("Evaluation Sample RFPs", len(list(rfp_dir.glob("*.*"))) if rfp_dir.exists() else 0)
    c2.metric("Ground-Truth Structural Outlines", len(gt_files))

    for gt_path in gt_files:
        data = json.loads(gt_path.read_text(encoding="utf-8"))
        with st.expander(f"{data.get('rfp_id')} — {data.get('rfp_title')} ({data.get('sample_file')})"):
            st.json(data)

    st.divider()
    col_a, col_b = st.columns(2)

    with col_a:
        st.markdown("### 5-RFP Live LLM Evaluation")
        settings = get_settings()
        if st.button("Run 5-Sample RFP Evaluation", type="primary", width="stretch"):
            if not settings.has_active_llm_credentials():
                st.error("Configure an LLM API key in `.env` to run live LLM evaluation.")
            else:
                from eval.run_eval import evaluate_all_samples

                with st.spinner("Running 5-RFP evaluation against ground truth..."):
                    report = evaluate_all_samples()
                st.session_state["last_eval_report"] = report

        if "last_eval_report" in st.session_state:
            rep = st.session_state["last_eval_report"]
            st.metric("Average Section Recall", f"{rep.get('average_section_recall', 0) * 100:.1f}%")
            st.dataframe(rep.get("samples", []), width="stretch", hide_index=True)

    with col_b:
        st.markdown("### Automated Guardrail Test Suite")
        if st.button("Run Guardrail & System Tests (pytest)", width="stretch"):
            with st.spinner("Executing pytest guardrail suite..."):
                proc = subprocess.run(
                    [sys.executable, "-m", "pytest", "-v", "tests/test_guardrails.py"],
                    cwd=str(PROJECT_ROOT),
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                st.session_state["last_guardrail_test"] = {
                    "returncode": proc.returncode,
                    "output": proc.stdout + "\n" + proc.stderr,
                }
        if "last_guardrail_test" in st.session_state:
            res = st.session_state["last_guardrail_test"]
            if res["returncode"] == 0:
                st.success("All guardrail tests passed.")
            else:
                st.error("Some guardrail tests failed.")
            st.code(res["output"], language="text")
