"""Typed Pydantic schemas for structured RFP response drafts, citations, capabilities, and gaps."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from rfpilot.schemas.governance import ApprovalTier, TeamScope


class CapabilityReference(BaseModel):
    """A verified company capability referenced in a proposal section."""

    capability_name: str = Field(
        min_length=2,
        description="Name of the claimed capability or certification (e.g., ISO/IEC 27001:2022)",
    )
    source_doc_id: str = Field(
        min_length=3,
        description="Exact doc_id of the approved capability/security document",
    )
    approval_tier: ApprovalTier = Field(
        default=ApprovalTier.PUBLIC,
        description="Approval tier of the backing capability document",
    )
    evidence_excerpt: str = Field(
        default="",
        description="Supporting excerpt from the approved capability document",
    )


class SourceCitation(BaseModel):
    """Traceable reference to a retrieved knowledge-base document with approval tier."""

    doc_id: str = Field(min_length=3, description="Exact doc_id from retrieved MCP evidence")
    source_filename: str = Field(min_length=1, description="Filename of the cited document")
    doc_type: str = Field(
        description="past_win | past_loss | case_study | capability | security_compliance"
    )
    approval_tier: ApprovalTier = Field(
        default=ApprovalTier.INTERNAL,
        description="Governance approval tier of the cited source document",
    )
    page_number: int | str | None = Field(
        default=None,
        description="1-based page number for PDFs or N/A for DOCX",
    )
    relevant_excerpt: str = Field(
        default="",
        description="Short quote or fact supporting the claim",
    )


# Backward-compatible alias
Citation = SourceCitation


class ResponseGap(BaseModel):
    """Explicitly disclosed missing information or unsupported RFP requirement."""

    gap_id: str = Field(default="GAP-01", description="Sequential gap identifier")
    requirement: str = Field(min_length=3, description="RFP requirement lacking KB coverage")
    reason: str = Field(
        min_length=3,
        description="Why the gap exists (e.g., missing rate card, unverified regional attestation)",
    )
    severity: Literal["low", "medium", "high"] = Field(
        default="medium",
        description="Risk severity if left unresolved before submission",
    )
    recommended_owner: str = Field(
        default="Practice Lead / Commercial",
        description="Internal role responsible for resolving this gap",
    )


class DraftSection(BaseModel):
    """LLM-generated, source-grounded response draft for one RFP section."""

    section_id: str = Field(min_length=2, description="Section identifier (e.g., SEC-01)")
    section_title: str = Field(min_length=2, description="Human-readable section title")
    draft_markdown: str = Field(
        min_length=10,
        description="Structured proposal response in Markdown with inline [doc_id] citations",
    )
    capability_references: list[CapabilityReference] = Field(
        default_factory=list,
        description="Explicit list of capability claims grounded in approved capability docs",
    )
    citations: list[SourceCitation] = Field(
        default_factory=list,
        description="Traceable source citations backing every factual claim",
    )
    response_gaps: list[ResponseGap] = Field(
        default_factory=list,
        description="Structured missing information and unsupported requirements",
    )
    missing_information: list[str] = Field(
        default_factory=list,
        description="Concise list of missing information items (auto-synced with response_gaps)",
    )
    confidence_score: float = Field(
        ge=0.0,
        le=1.0,
        description="Model confidence in evidence coverage (0.0 to 1.0)",
    )
    recommended_approval_tier: ApprovalTier = Field(
        default=ApprovalTier.TIER_2_LEAD,
        description="Recommended governance review tier",
    )

    @field_validator("missing_information", mode="after")
    @classmethod
    def _sync_gaps(cls, v: list[str], info) -> list[str]:
        gaps = info.data.get("response_gaps") or []
        if not v and gaps:
            return [f"{g.requirement}: {g.reason}" for g in gaps]
        return v


class RFPResponseDraft(BaseModel):
    """Complete structured RFP response draft aggregating all drafted sections."""

    run_id: str = Field(min_length=3)
    client_name: str = Field(min_length=1)
    rfp_title: str = Field(min_length=1)
    team_scope: TeamScope = TeamScope.ALL
    sections: list[DraftSection] = Field(min_length=1)
    overall_approval_tier: ApprovalTier = ApprovalTier.TIER_2_LEAD
    total_gaps: int = Field(default=0, ge=0)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
