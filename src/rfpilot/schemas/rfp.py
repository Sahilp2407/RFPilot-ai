"""RFP extraction, retrieval evidence, and win-theme schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

SectionType = Literal[
    "executive_summary",
    "technical_architecture",
    "security_compliance",
    "delivery_methodology",
    "pricing_commercial",
    "team_credentials",
    "general",
]


class RFPSection(BaseModel):
    """A single structured section extracted from an uploaded RFP."""

    section_id: str = Field(description="Unique identifier like SEC-01")
    title: str = Field(description="Section title from the RFP")
    section_type: SectionType = Field(description="Normalized functional section category")
    requirements: list[str] = Field(
        default_factory=list,
        description="Explicit requirements, deliverables, or questions in this section",
    )
    raw_excerpt: str = Field(description="Relevant source text from the RFP")


class ExtractedRFP(BaseModel):
    """Structured representation of a parsed RFP document."""

    client_name: str = Field(description="Prospective client organization name")
    rfp_title: str = Field(description="Title or subject of the RFP")
    industry: str = Field(description="Client industry sector")
    summary: str = Field(description="Brief 2-3 sentence overview of the RFP scope")
    sections: list[RFPSection] = Field(min_length=1)


class RetrievedChunk(BaseModel):
    """Grounded evidence chunk returned by RAG / MCP knowledge server."""

    doc_id: str
    source_filename: str
    doc_type: str
    section_type: str
    page_number: int | str | None = None
    chunk_id: str = ""
    outcome: str = "na"
    confidentiality_level: str = "INTERNAL"
    team_scope: str = "all"
    approval_tier: str = "INTERNAL"
    similarity_score: float = 0.0
    content: str


class WinTheme(BaseModel):
    """A persuasive win theme synthesized from past wins and loss lessons."""

    theme_title: str
    rationale: str
    supporting_doc_ids: list[str] = Field(default_factory=list)
    pitfall_to_avoid: str | None = None


class WinThemeSet(BaseModel):
    """Collection of win themes for a specific RFP section."""

    section_id: str
    themes: list[WinTheme] = Field(default_factory=list)
