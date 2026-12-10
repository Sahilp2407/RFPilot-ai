"""Guardrail validation schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from rfpilot.schemas.governance import ApprovalTier


class GuardrailViolation(BaseModel):
    """A single policy, grounding, or capability violation detected in a draft."""

    rule_name: str
    severity: Literal["warning", "blocking"]
    claim_text: str
    reason: str


class GuardrailReport(BaseModel):
    """Result of running deterministic + LLM guardrails on a DraftSection."""

    section_id: str
    passed: bool
    violations: list[GuardrailViolation] = Field(default_factory=list)
    final_approval_tier: ApprovalTier = ApprovalTier.TIER_2_LEAD
    summary: str = ""
