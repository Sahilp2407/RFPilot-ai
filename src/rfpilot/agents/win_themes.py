"""Pydantic AI agent for synthesizing win themes from past wins and loss lessons."""

from __future__ import annotations

from typing import Any

from pydantic_ai import Agent

from rfpilot.agents._retry import run_agent_sync_with_retry
from rfpilot.config import get_pydantic_ai_model, resolve_output_type
from rfpilot.schemas.rfp import RetrievedChunk, RFPSection, WinThemeSet

_SYSTEM_PROMPT = """You are a Senior Proposal Strategist.
Given an RFP section's requirements and retrieved evidence (past winning proposals, past losing post-mortems, and case studies), synthesize 2-3 concrete Win Themes.
Rules:
- Only reference doc_ids actually present in the provided evidence.
- If past losing proposals highlight pitfalls (e.g. missing regional certifications, vague SLAs, generic staffing), capture them in `pitfall_to_avoid`.
- Never invent client names, metrics, or capabilities."""


def build_win_theme_agent(model: Any | None = None) -> Agent[None, WinThemeSet]:
    """Create the Pydantic AI win-theme synthesizer agent."""
    return Agent(
        model=model or get_pydantic_ai_model(),
        output_type=resolve_output_type(WinThemeSet, model=model),
        system_prompt=_SYSTEM_PROMPT,
    )


def _format_chunks(label: str, chunks: list[RetrievedChunk]) -> str:
    if not chunks:
        return f"### {label}\n(None retrieved)\n"
    lines = [f"### {label}"]
    for c in chunks:
        lines.append(
            f"- [{c.doc_id}] ({c.source_filename}, outcome={c.outcome}, score={c.similarity_score}): {c.content}"
        )
    return "\n".join(lines) + "\n"


def synthesize_win_themes(
    *,
    section: RFPSection,
    past_wins: list[RetrievedChunk],
    past_losses: list[RetrievedChunk],
    case_studies: list[RetrievedChunk],
    model: Any | None = None,
) -> WinThemeSet:
    """Synthesize grounded win themes for a single RFP section."""
    agent = build_win_theme_agent(model=model)
    prompt = (
        f"Section ID: {section.section_id}\n"
        f"Title: {section.title} ({section.section_type})\n"
        f"Requirements:\n- " + "\n- ".join(section.requirements or [section.raw_excerpt[:300]]) + "\n\n"
        + _format_chunks("Past Winning Proposals", past_wins)
        + _format_chunks("Past Losing Proposals (Pitfalls)", past_losses)
        + _format_chunks("Case Studies", case_studies)
    )
    output = run_agent_sync_with_retry(
        agent, prompt, agent_name=f"WinThemeExtractor({section.section_id})"
    )
    output.section_id = section.section_id
    return output
