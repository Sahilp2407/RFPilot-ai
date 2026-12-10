"""Pydantic AI agent for drafting source-grounded, citation-backed RFP section responses."""

from __future__ import annotations

from typing import Any

from pydantic_ai import Agent

from rfpilot.agents._retry import run_agent_sync_with_retry
from rfpilot.config import get_pydantic_ai_model, resolve_output_type
from rfpilot.schemas.draft import DraftSection
from rfpilot.schemas.rfp import RetrievedChunk, RFPSection, WinThemeSet

_SYSTEM_PROMPT = """You are a Principal Proposal Architect drafting an enterprise RFP response.
CRITICAL GROUNDING RULES:
1. Every capability, certification, architecture pattern, and client outcome you write MUST be grounded in the provided Retrieved Evidence.
2. Cite sources inline using [DOC_ID] (e.g., [DOC-CAP-001]) and populate the `citations` list using exact `doc_id`, `source_filename`, and `doc_type` values from the evidence.
3. NEVER invent capabilities, certifications (e.g. FedRAMP High if not in capabilities), pricing rates, or client stories.
4. If the RFP asks for something not supported by the Retrieved Evidence (or restricted/unavailable), explicitly list it in `missing_information` and note in the draft that human confirmation is required.
5. Set `recommended_approval_tier`:
   - `tier_1_standard`: fully grounded in public/internal standard capabilities, no gaps.
   - `tier_2_lead`: minor gaps or confidential case studies used.
   - `tier_3_executive`: major gaps, commercial/pricing/SLA commitments, or restricted policies."""


def build_drafter_agent(model: Any | None = None) -> Agent[None, DraftSection]:
    """Create the Pydantic AI response drafter agent."""
    return Agent(
        model=model or get_pydantic_ai_model(),
        output_type=resolve_output_type(DraftSection, model=model),
        system_prompt=_SYSTEM_PROMPT,
    )


def _format_evidence_block(evidence: dict[str, list[RetrievedChunk]]) -> str:
    blocks: list[str] = []
    for category, chunks in evidence.items():
        blocks.append(f"## {category.upper()}")
        if not chunks:
            blocks.append("(No accessible documents found for this category under current scope/clearance)")
            continue
        for c in chunks:
            blocks.append(
                f"- doc_id={c.doc_id} | file={c.source_filename} | doc_type={c.doc_type} "
                f"| conf={c.confidentiality_level} | tier={c.approval_tier}\n  {c.content}"
            )
    return "\n".join(blocks)


def draft_section_response(
    *,
    section: RFPSection,
    win_themes: WinThemeSet,
    evidence: dict[str, list[RetrievedChunk]],
    guardrail_feedback: str | None = None,
    model: Any | None = None,
) -> DraftSection:
    """Draft a grounded response for one RFP section."""
    agent = build_drafter_agent(model=model)
    themes_text = "\n".join(
        f"- {t.theme_title}: {t.rationale} (Avoid: {t.pitfall_to_avoid or 'N/A'})"
        for t in win_themes.themes
    )
    feedback_block = (
        f"\n\nPREVIOUS GUARDRAIL VIOLATIONS TO FIX:\n{guardrail_feedback}\n"
        if guardrail_feedback
        else ""
    )
    prompt = (
        f"Draft response for Section {section.section_id}: {section.title} ({section.section_type})\n"
        f"Requirements:\n- " + "\n- ".join(section.requirements or [section.raw_excerpt[:400]]) + "\n\n"
        f"Win Themes:\n{themes_text or '(None)'}\n\n"
        f"Retrieved Evidence:\n{_format_evidence_block(evidence)}"
        f"{feedback_block}"
    )
    draft = run_agent_sync_with_retry(
        agent, prompt, agent_name=f"ResponseDrafter({section.section_id})"
    )
    draft.section_id = section.section_id
    draft.section_title = section.title
    return draft
