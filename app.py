"""RFPilot AI — Enterprise Streamlit Application (10-Page SaaS Dashboard)."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

# Ensure src/ and project root are importable when launched via `streamlit run app.py`
ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
for p in (str(SRC), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from rfpilot.config import get_settings
from rfpilot.logging_config import setup_logging
from rfpilot.storage.sqlite_store import SQLiteStore
from rfpilot.ui.page_analysis import render_rfp_analysis
from rfpilot.ui.page_audit import render_audit_logs
from rfpilot.ui.page_dashboard import render_dashboard
from rfpilot.ui.page_eval import render_evaluation
from rfpilot.ui.page_library import render_source_library
from rfpilot.ui.page_past_responses import render_past_responses_library
from rfpilot.ui.page_processing import render_agent_processing
from rfpilot.ui.page_review import render_sales_review
from rfpilot.ui.page_settings import render_settings_page
from rfpilot.ui.page_upload import render_upload_rfp

setup_logging()
st.set_page_config(
    page_title="RFPilot AI | TechNova Enterprise Demo",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Clean Enterprise SaaS CSS (White background, Navy Blue & subtle Blue accents, high-contrast text)
st.html(
    """
<style>
    :root {
        --primary-color: #1E3A8A;
        --background-color: #FFFFFF;
        --secondary-background-color: #F8FAFC;
        --text-color: #0F172A;
    }
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
        background-color: #FFFFFF !important;
        color: #0F172A !important;
    }
    [data-testid="stHeader"] {
        background-color: #FFFFFF !important;
        border-bottom: 1px solid #E2E8F0;
    }
    section[data-testid="stSidebar"] {
        background-color: #F8FAFC !important;
        border-right: 1px solid #E2E8F0;
    }
    section[data-testid="stSidebar"] * {
        color: #0F172A !important;
    }
    .stApp p, .stApp span, .stApp label, .stApp li, .stApp div {
        color: #0F172A;
    }
    h1, h2, h3, h4 {
        color: #0F172A !important;
        font-weight: 600 !important;
    }
    .stCaption, [data-testid="stCaptionContainer"] * {
        color: #475569 !important;
    }
    div[data-testid="stMetric"] {
        background-color: #F8FAFC !important;
        border: 1px solid #CBD5E1 !important;
        border-left: 4px solid #1E3A8A !important;
        padding: 14px 18px !important;
        border-radius: 8px !important;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }
    [data-testid="stMetricLabel"] p, [data-testid="stMetricLabel"] {
        color: #475569 !important;
        font-size: 0.88rem !important;
        font-weight: 600 !important;
    }
    [data-testid="stMetricValue"] div, [data-testid="stMetricValue"] {
        color: #1E3A8A !important;
        font-size: 1.85rem !important;
        font-weight: 700 !important;
    }
    [data-testid="stAlert"] {
        border-radius: 8px !important;
    }
    [data-testid="stAlert"] * {
        color: #0F172A !important;
    }
    code {
        background-color: #EFF6FF !important;
        color: #1E3A8A !important;
        padding: 2px 6px !important;
        border-radius: 4px !important;
        border: 1px solid #DBEAFE;
    }
    .stButton > button[kind="primary"] {
        background-color: #1E3A8A !important;
        border-color: #1E3A8A !important;
        color: #FFFFFF !important;
    }
    .stButton > button[kind="primary"] * {
        color: #FFFFFF !important;
    }
    .stButton > button[kind="primary"]:hover {
        background-color: #1D4ED8 !important;
        border-color: #1D4ED8 !important;
    }
    .stButton > button[kind="secondary"] {
        background-color: #FFFFFF !important;
        border: 1px solid #CBD5E1 !important;
        color: #0F172A !important;
    }
    div[data-testid="stExpander"] {
        background-color: #FFFFFF !important;
        border: 1px solid #E2E8F0 !important;
        border-radius: 8px !important;
    }
    div[data-baseweb="select"] > div,
    div[data-baseweb="input"] > div,
    textarea {
        background-color: #FFFFFF !important;
        color: #0F172A !important;
        border-color: #CBD5E1 !important;
    }
</style>
"""
)

PAGES = [
    "1. Dashboard",
    "2. Upload RFP",
    "3. RFP Analysis",
    "4. AI Draft Generator",
    "5. Draft Review & Approval",
    "6. Past Responses Library",
    "7. Case Studies & Capabilities",
    "8. Evaluation Dashboard",
    "9. Audit Logs",
    "10. Settings & Provider Configuration",
]


def main() -> None:
    settings = get_settings()
    sql = SQLiteStore()

    with st.sidebar:
        st.markdown("### RFPilot AI")
        st.caption("Accenture PS #48 • TechNova Synthetic Demo")
        st.divider()

        page = st.radio("Navigation", PAGES, label_visibility="collapsed")

        st.divider()
        st.info("**Demo Flow:**\n`2. Upload` → `3. Analysis` → `4. AI Generator` → `5. Review & Export`")
        st.markdown("**Provider Status**")
        st.caption(f"LLM: `{settings.llm_provider}:{settings.llm_model}`")
        st.caption(f"Embeddings: `{settings.embedding_provider}`")
        if settings.has_active_llm_credentials():
            st.success("LLM Credentials: Configured")
        else:
            st.warning("LLM Credentials: Missing (.env)")

    if page == "1. Dashboard":
        render_dashboard(sql)
    elif page == "2. Upload RFP":
        render_upload_rfp(sql)
    elif page == "3. RFP Analysis":
        render_rfp_analysis(sql)
    elif page == "4. AI Draft Generator":
        render_agent_processing(sql)
    elif page == "5. Draft Review & Approval":
        render_sales_review(sql)
    elif page == "6. Past Responses Library":
        render_past_responses_library(sql)
    elif page == "7. Case Studies & Capabilities":
        render_source_library(sql)
    elif page == "8. Evaluation Dashboard":
        render_evaluation()
    elif page == "9. Audit Logs":
        render_audit_logs(sql)
    elif page == "10. Settings & Provider Configuration":
        render_settings_page()


if __name__ == "__main__":
    main()
