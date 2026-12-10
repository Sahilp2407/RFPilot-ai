"""Pydantic AI agent for extracting structured sections and requirements from raw RFP text."""

from __future__ import annotations

from typing import Any

from pydantic_ai import Agent

from rfpilot.agents._retry import run_agent_sync_with_retry
from rfpilot.config import get_pydantic_ai_model, resolve_output_type
from rfpilot.schemas.rfp import ExtractedRFP

_SYSTEM_PROMPT = """You are an Enterprise RFP Analyst.
Given the raw text of an uploaded RFP document, extract:
1. client_name, rfp_title, industry, and a concise 2-3 sentence summary.
2. Every distinct functional section in the RFP, assigning each a sequential section_id (SEC-01, SEC-02, ...).
3. Classify each section's section_type into one of:
   - executive_summary
   - technical_architecture
   - security_compliance
   - delivery_methodology
   - pricing_commercial
   - team_credentials
   - general
4. Extract all explicit requirements, deliverables, and evaluation questions into `requirements`, and preserve a concise `raw_excerpt`.
Never invent requirements that are not present in the RFP text."""


def build_extractor_agent(model: Any | None = None) -> Agent[None, ExtractedRFP]:
    """Create the Pydantic AI RFP section extractor agent."""
    return Agent(
        model=model or get_pydantic_ai_model(),
        output_type=resolve_output_type(ExtractedRFP, model=model),
        system_prompt=_SYSTEM_PROMPT,
    )


def extract_rfp_sections(raw_text: str, model: Any | None = None) -> ExtractedRFP:
    """Run the Pydantic AI extractor synchronously on raw RFP text with retry & error handling."""
    agent = build_extractor_agent(model=model)
    trimmed = raw_text[:28000]
    return run_agent_sync_with_retry(
        agent,
        f"Extract structured sections from this RFP:\n\n{trimmed}",
        agent_name="SectionExtractor",
    )
