"""Page 10: Settings & Provider Configuration."""

from __future__ import annotations

import streamlit as st

from rfpilot.config import get_pydantic_ai_model, get_settings


def _mask_secret(val: str | None) -> str:
    if not val:
        return "Not Configured"
    if len(val) <= 8:
        return "****"
    return f"{val[:4]}...{val[-4:]}"


def render_settings_page() -> None:
    st.markdown("## Settings & Provider Configuration")
    st.caption("Inspect active LLM and embedding providers, verify credentials safely, and test live connectivity.")

    settings = get_settings()

    c1, c2, c3 = st.columns(3)
    c1.metric("LLM Provider", settings.llm_provider)
    c2.metric("LLM Model", settings.llm_model)
    c3.metric("Embedding Provider", f"{settings.embedding_provider} ({settings.embedding_model})")

    st.divider()
    st.markdown("### Credential Status (Secrets Never Displayed in Full)")
    rows = [
        {"Provider": "Groq", "Env Variable": "GROQ_API_KEY", "Status": _mask_secret(settings.groq_api_key)},
        {"Provider": "OpenAI", "Env Variable": "OPENAI_API_KEY", "Status": _mask_secret(settings.openai_api_key)},
        {"Provider": "Google Gemini", "Env Variable": "GEMINI_API_KEY", "Status": _mask_secret(settings.gemini_api_key)},
        {"Provider": "Anthropic", "Env Variable": "ANTHROPIC_API_KEY", "Status": _mask_secret(settings.anthropic_api_key)},
        {"Provider": "OpenAI-Compatible", "Env Variable": "OPENAI_BASE_URL", "Status": settings.openai_base_url or "Not Configured"},
    ]
    st.dataframe(rows, width="stretch", hide_index=True)

    if settings.has_active_llm_credentials():
        st.success(f"Active provider `{settings.llm_provider}:{settings.llm_model}` has valid credentials configured.")
    else:
        st.warning(
            f"Credentials missing for `{settings.llm_provider}`. Copy `.env.example` to `.env` in the project root, "
            "add your API key, and restart Streamlit."
        )

    st.divider()
    st.markdown("### Test Live LLM Connection")
    if st.button("Test Configured LLM Provider", type="primary"):
        if not settings.has_active_llm_credentials():
            st.error("Cannot test LLM: credentials are missing in `.env`.")
        else:
            with st.spinner(f"Testing {settings.llm_provider}:{settings.llm_model}..."):
                try:
                    from pydantic_ai import Agent

                    agent = Agent(get_pydantic_ai_model(settings))
                    res = agent.run_sync("Reply with exactly: RFPILOT_CONNECTION_OK")
                    st.success(f"Live LLM responded: `{res.output}`")
                except Exception as exc:
                    st.error(f"LLM connection failed: {exc}")

    with st.expander("How to Configure `.env`"):
        st.code(
            """# Copy .env.example to .env and set your provider:
LLM_PROVIDER=google
LLM_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=your_gemini_key_here

# Or for OpenAI:
# LLM_PROVIDER=openai
# LLM_MODEL=gpt-4o-mini
# OPENAI_API_KEY=your_openai_key_here

EMBEDDING_PROVIDER=huggingface
EMBEDDING_MODEL=all-MiniLM-L6-v2
""",
            language="bash",
        )
