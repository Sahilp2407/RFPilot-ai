"""Integration tests for all 6 custom MCP server tools over real stdio transport."""

from __future__ import annotations

import os

import pytest

from rfpilot.mcp_client.client import MCPKnowledgeClient

# Ensure offline HF cache is used in sandboxed test runs
os.environ.setdefault("HF_HUB_OFFLINE", "1")


def test_mcp_tool_discovery():
    client = MCPKnowledgeClient()
    tools = set(client.list_tools())
    expected = {
        "search_past_rfps",
        "search_case_studies",
        "get_company_capabilities",
        "get_win_loss_status",
        "check_document_approval",
        "get_document_details",
    }
    assert expected.issubset(tools)


def test_mcp_search_past_rfps_and_case_studies():
    client = MCPKnowledgeClient()

    wins_resp = client.call_tool(
        "search_past_rfps",
        {
            "query": "multi-region cloud landing zone Kubernetes Terraform",
            "section_type": "technical_architecture",
            "outcome": "won",
            "team_scope": "cloud",
            "user_clearance": "INTERNAL",
            "top_k": 3,
        },
    )
    assert wins_resp["count"] >= 1
    wins = wins_resp["results"]
    assert wins[0]["doc_id"] == "TN-WIN-001"
    assert wins[0]["outcome"] == "won"

    cs_resp = client.call_tool(
        "search_case_studies",
        {
            "query": "banking cloud migration availability RTO TCO",
            "industry": "financial_services",
            "team_scope": "cloud",
            "user_clearance": "PUBLIC",
            "top_k": 2,
        },
    )
    assert cs_resp["count"] >= 1
    assert all(c["approval_tier"] == "PUBLIC" for c in cs_resp["results"])


def test_mcp_get_company_capabilities_and_win_loss_status():
    client = MCPKnowledgeClient()

    caps_resp = client.call_tool(
        "get_company_capabilities",
        {
            "query": "ISO 27001 SOC 2 Type II cloud engineering",
            "team_scope": "cloud",
            "user_clearance": "PUBLIC",
            "include_security": True,
            "top_k": 3,
        },
    )
    assert caps_resp["count"] >= 1
    assert all(c["approval_tier"] == "PUBLIC" for c in caps_resp["results"])

    status = client.call_tool(
        "get_win_loss_status",
        {"team_scope": "all", "user_clearance": "INTERNAL"},
    )
    assert status["won_count"] >= 1
    assert status["lost_count"] >= 1
    assert status["restricted_filtered_count"] >= 1


def test_mcp_check_approval_and_restricted_blocking():
    client = MCPKnowledgeClient()

    # INTERNAL user checking RESTRICTED document TN-CAP-003 must be denied
    check_denied = client.call_tool(
        "check_document_approval",
        {
            "document_id": "TN-CAP-003",
            "team_scope": "all",
            "user_clearance": "INTERNAL",
        },
    )
    assert check_denied["exists"] is True
    assert check_denied["authorized"] is False
    assert check_denied["document_approval_tier"] == "RESTRICTED"

    # Attempting get_document_details on RESTRICTED doc as INTERNAL must fail
    with pytest.raises(RuntimeError, match="Access denied"):
        client.call_tool(
            "get_document_details",
            {
                "document_id": "TN-CAP-003",
                "team_scope": "all",
                "user_clearance": "INTERNAL",
            },
        )

    # RESTRICTED user CAN retrieve TN-CAP-003 details
    details_ok = client.call_tool(
        "get_document_details",
        {
            "document_id": "TN-CAP-003",
            "team_scope": "all",
            "user_clearance": "RESTRICTED",
        },
    )
    assert details_ok["document_id"] == "TN-CAP-003"
    assert details_ok["approval_tier"] == "RESTRICTED"


def test_mcp_invalid_input_validation():
    client = MCPKnowledgeClient()
    with pytest.raises(RuntimeError, match="Invalid team_scope"):
        client.call_tool(
            "get_win_loss_status",
            {"team_scope": "invalid_scope", "user_clearance": "INTERNAL"},
        )
