
from __future__ import annotations

import json
import logging
import sys
from functools import lru_cache
from typing import Any, Literal

try:
    from mcp.server.mcpserver import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
except ImportError:
    from mcp.server.fastmcp import FastMCP as MCPServer  # type: ignore[no-redef]
    ToolError = ValueError  # type: ignore[misc, assignment]

from rfpilot.schemas.governance import (
    APPROVAL_TIER_RANK,
    AuditLogEntry,
    can_user_access_tier,
)
from rfpilot.storage.chroma_store import ChromaKnowledgeStore
from rfpilot.storage.sqlite_store import SQLiteStore

# IMPORTANT: stdio MCP servers must never write logs to stdout.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | rfpilot-mcp | %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("rfpilot.mcp_server")

mcp = MCPServer("rfpilot-knowledge-server")

VALID_SCOPES = {"all", "cloud", "data_ai", "cybersecurity", "erp"}
VALID_TIERS = {"PUBLIC", "INTERNAL", "RESTRICTED"}


@lru_cache(maxsize=1)
def _get_chroma() -> ChromaKnowledgeStore:
    return ChromaKnowledgeStore()


@lru_cache(maxsize=1)
def _get_sqlite() -> SQLiteStore:
    return SQLiteStore()


def _validate_governance_args(team_scope: str, user_clearance: str, top_k: int | None = None) -> tuple[str, str]:
    scope = team_scope.strip().lower()
    if scope not in VALID_SCOPES:
        raise ToolError(f"Invalid team_scope '{team_scope}'. Allowed: {sorted(VALID_SCOPES)}")

    clearance = user_clearance.strip().upper()
    if clearance not in VALID_TIERS:
        raise ToolError(f"Invalid user_clearance '{user_clearance}'. Allowed: {sorted(VALID_TIERS)}")

    if top_k is not None and not (1 <= top_k <= 20):
        raise ToolError("top_k must be between 1 and 20.")
    return scope, clearance


def _audit(actor_tool: str, action: str, details: dict[str, Any], severity: str = "INFO") -> None:
    _get_sqlite().log_audit(
        AuditLogEntry(
            actor=f"mcp:{actor_tool}",
            action=action,
            severity=severity,  # type: ignore[arg-type]
            details=details,
        )
    )


def _check_doc_access(doc: dict[str, Any], scope: str, clearance: str) -> tuple[bool, str]:
    doc_tier = str(doc.get("approval_tier") or doc.get("confidentiality_level") or "RESTRICTED").upper()
    doc_scope = str(doc.get("team_scope") or "all").lower()

    if not can_user_access_tier(clearance, doc_tier):
        return False, (
            f"Access denied: document '{doc['doc_id']}' requires '{doc_tier}' clearance "
            f"(caller has '{clearance}')."
        )
    if scope != "all" and doc_scope not in {scope, "all"}:
        return False, (
            f"Access denied: document '{doc['doc_id']}' belongs to team_scope '{doc_scope}' "
            f"(caller scope is '{scope}')."
        )
    return True, "Authorized"


@mcp.tool()
def search_past_rfps(
    query: str,
    section_type: str = "all",
    outcome: Literal["won", "lost", "all"] = "won",
    team_scope: str = "all",
    user_clearance: str = "INTERNAL",
    top_k: int = 4,
) -> dict[str, Any]:
    """Search past winning or losing RFP responses with section-aware and governance filters."""
    if not query.strip():
        raise ToolError("query must be a non-empty string.")
    scope, clearance = _validate_governance_args(team_scope, user_clearance, top_k)

    doc_types = (
        ["past_win"] if outcome == "won" else ["past_loss"] if outcome == "lost" else ["past_win", "past_loss"]
    )
    chunks = _get_chroma().query_with_governance(
        query=query,
        max_confidentiality=clearance,
        team_scope=scope,
        doc_types=doc_types,
        section_type=section_type,
        outcome=outcome if outcome in {"won", "lost"} else None,
        top_k=top_k,
    )
    _audit(
        "search_past_rfps",
        "MCP_SEARCH_PAST_RFPS",
        {"outcome": outcome, "section_type": section_type, "scope": scope, "clearance": clearance, "hits": len(chunks)},
    )
    return {
        "count": len(chunks),
        "team_scope": scope,
        "user_clearance": clearance,
        "results": [c.model_dump() for c in chunks],
    }


@mcp.tool()
def search_case_studies(
    query: str,
    industry: str = "all",
    team_scope: str = "all",
    user_clearance: str = "INTERNAL",
    top_k: int = 3,
) -> dict[str, Any]:
    """Search verified synthetic TechNova Solutions case studies."""
    if not query.strip():
        raise ToolError("query must be a non-empty string.")
    scope, clearance = _validate_governance_args(team_scope, user_clearance, top_k)

    chunks = _get_chroma().query_with_governance(
        query=query,
        max_confidentiality=clearance,
        team_scope=scope,
        doc_types=["case_study"],
        industry=industry,
        top_k=top_k,
    )
    _audit(
        "search_case_studies",
        "MCP_SEARCH_CASE_STUDIES",
        {"industry": industry, "scope": scope, "clearance": clearance, "hits": len(chunks)},
    )
    return {
        "count": len(chunks),
        "team_scope": scope,
        "user_clearance": clearance,
        "results": [c.model_dump() for c in chunks],
    }


@mcp.tool()
def get_company_capabilities(
    query: str,
    team_scope: str = "all",
    user_clearance: str = "INTERNAL",
    include_security: bool = True,
    top_k: int = 4,
) -> dict[str, Any]:
    """Retrieve approved TechNova Solutions capability and security/compliance chunks."""
    if not query.strip():
        raise ToolError("query must be a non-empty string.")
    scope, clearance = _validate_governance_args(team_scope, user_clearance, top_k)

    doc_types = ["capability", "security_compliance"] if include_security else ["capability"]
    chunks = _get_chroma().query_with_governance(
        query=query,
        max_confidentiality=clearance,
        team_scope=scope,
        doc_types=doc_types,
        top_k=top_k,
    )
    _audit(
        "get_company_capabilities",
        "MCP_GET_CAPABILITIES",
        {"include_security": include_security, "scope": scope, "clearance": clearance, "hits": len(chunks)},
    )
    return {
        "count": len(chunks),
        "team_scope": scope,
        "user_clearance": clearance,
        "results": [c.model_dump() for c in chunks],
    }


@mcp.tool()
def get_win_loss_status(
    team_scope: str = "all",
    user_clearance: str = "INTERNAL",
    industry: str = "all",
) -> dict[str, Any]:
    """Return win/loss portfolio summary and accessible past RFP records under caller governance."""
    scope, clearance = _validate_governance_args(team_scope, user_clearance)
    docs = _get_sqlite().list_documents()

    wins: list[dict[str, Any]] = []
    losses: list[dict[str, Any]] = []
    blocked_count = 0

    for d in docs:
        if d["doc_type"] not in {"past_win", "past_loss"}:
            continue
        if industry != "all" and d["industry"] not in {industry, "cross_industry"}:
            continue
        allowed, _ = _check_doc_access(d, scope, clearance)
        if not allowed:
            blocked_count += 1
            continue
        summary = {
            "document_id": d["doc_id"],
            "title": d["title"],
            "industry": d["industry"],
            "team_scope": d["team_scope"],
            "approval_tier": d["approval_tier"],
            "outcome": d["outcome"],
        }
        if d["outcome"] == "won":
            wins.append(summary)
        elif d["outcome"] == "lost":
            losses.append(summary)

    _audit(
        "get_win_loss_status",
        "MCP_GET_WIN_LOSS_STATUS",
        {"scope": scope, "clearance": clearance, "wins": len(wins), "losses": len(losses), "blocked": blocked_count},
    )
    return {
        "team_scope": scope,
        "user_clearance": clearance,
        "won_count": len(wins),
        "lost_count": len(losses),
        "restricted_filtered_count": blocked_count,
        "wins": wins,
        "losses": losses,
    }


@mcp.tool()
def check_document_approval(
    document_id: str,
    team_scope: str = "all",
    user_clearance: str = "INTERNAL",
) -> dict[str, Any]:
    """Check whether a document exists and whether the caller is authorized under approval-tier & scope policy."""
    if not document_id.strip():
        raise ValueError("document_id must be a non-empty string.")
    scope, clearance = _validate_governance_args(team_scope, user_clearance)

    doc = _get_sqlite().get_document(document_id.strip())
    if not doc:
        _audit("check_document_approval", "MCP_DOC_NOT_FOUND", {"document_id": document_id}, severity="WARN")
        return {
            "document_id": document_id,
            "exists": False,
            "authorized": False,
            "reason": f"Document '{document_id}' not found in knowledge library.",
        }

    authorized, reason = _check_doc_access(doc, scope, clearance)
    _audit(
        "check_document_approval",
        "MCP_CHECK_APPROVAL",
        {"document_id": doc["doc_id"], "authorized": authorized, "clearance": clearance, "scope": scope},
        severity="INFO" if authorized else "BLOCK",
    )
    # Do NOT leak restricted title/details when unauthorized
    return {
        "document_id": doc["doc_id"],
        "exists": True,
        "authorized": authorized,
        "document_approval_tier": doc["approval_tier"],
        "document_team_scope": doc["team_scope"],
        "caller_clearance": clearance,
        "caller_scope": scope,
        "reason": reason,
    }


@mcp.tool()
def get_document_details(
    document_id: str,
    team_scope: str = "all",
    user_clearance: str = "INTERNAL",
) -> dict[str, Any]:
    """Return full metadata for an authorized document. Blocks RESTRICTED docs for unauthorized users."""
    if not document_id.strip():
        raise ToolError("document_id must be a non-empty string.")
    scope, clearance = _validate_governance_args(team_scope, user_clearance)

    doc = _get_sqlite().get_document(document_id.strip())
    if not doc:
        _audit("get_document_details", "MCP_DOC_NOT_FOUND", {"document_id": document_id}, severity="WARN")
        raise ToolError(f"Document '{document_id}' does not exist.")

    authorized, reason = _check_doc_access(doc, scope, clearance)
    if not authorized:
        _audit(
            "get_document_details",
            "MCP_ACCESS_BLOCKED",
            {"document_id": doc["doc_id"], "clearance": clearance, "scope": scope, "reason": reason},
            severity="BLOCK",
        )
        raise ToolError(reason)

    _audit(
        "get_document_details",
        "MCP_GET_DOC_DETAILS",
        {"document_id": doc["doc_id"], "clearance": clearance, "scope": scope},
    )
    return {
        "document_id": doc["doc_id"],
        "title": doc["title"],
        "document_type": doc["doc_type"],
        "industry": doc["industry"],
        "technologies": json.loads(doc.get("technologies_json") or "[]"),
        "outcome": doc["outcome"],
        "approval_tier": doc["approval_tier"],
        "team_scope": doc["team_scope"],
        "allowed_sections": json.loads(doc.get("allowed_sections_json") or "[]"),
        "source_file": doc.get("source_file") or doc["filename"],
        "chunk_count": doc["chunk_count"],
        "is_synthetic": bool(doc["is_synthetic"]),
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
