"""Governance, approval-tier access policy, confidentiality, and audit schemas."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class ConfidentialityLevel(str, Enum):
    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    RESTRICTED = "RESTRICTED"


APPROVAL_TIER_RANK: dict[str, int] = {
    "PUBLIC": 0,
    "INTERNAL": 1,
    "RESTRICTED": 2,
    # Backward-compatible lowercase aliases
    "public": 0,
    "internal": 1,
    "confidential": 1,
    "restricted": 2,
}

# Alias for existing imports
CONFIDENTIALITY_RANK = APPROVAL_TIER_RANK


class TeamScope(str, Enum):
    ALL = "all"
    CLOUD = "cloud"
    DATA_AI = "data_ai"
    CYBERSECURITY = "cybersecurity"
    ERP = "erp"


class ApprovalTier(str, Enum):
    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    RESTRICTED = "RESTRICTED"
    # Workflow review tier aliases
    TIER_1_STANDARD = "tier_1_standard"
    TIER_2_LEAD = "tier_2_lead"
    TIER_3_EXECUTIVE = "tier_3_executive"


def can_user_access_tier(user_clearance: str, doc_approval_tier: str) -> bool:
    """Consistent policy: a user may only view references at or below their clearance tier."""
    user_rank = APPROVAL_TIER_RANK.get(user_clearance, 0)
    doc_rank = APPROVAL_TIER_RANK.get(doc_approval_tier, 2)
    return doc_rank <= user_rank


class UserContext(BaseModel):
    """Caller identity and access-control scope for retrieval and audit logging."""

    user_id: str = "sales_lead_demo"
    team_scope: TeamScope = TeamScope.ALL
    max_confidentiality: ConfidentialityLevel = ConfidentialityLevel.INTERNAL


class HumanReviewDecision(BaseModel):
    """Human-in-the-loop review decision for a single drafted section."""

    section_id: str
    decision: Literal["approved", "revision_requested", "rejected"]
    reviewer_id: str = "sales_reviewer"
    edited_markdown: str | None = None
    comment: str = ""
    decided_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AuditLogEntry(BaseModel):
    """Immutable audit log record."""

    run_id: str | None = None
    actor: str
    action: str
    severity: Literal["INFO", "WARN", "BLOCK"] = "INFO"
    details: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
