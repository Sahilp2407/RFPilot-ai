"""Tests for DOCX and Markdown proposal export and human-approval gating."""

from __future__ import annotations

from pathlib import Path

import pytest

from rfpilot.export.exporter import export_to_docx, export_to_markdown, export_to_pdf
from rfpilot.ingestion.loaders import load_document_text, load_docx_text


def test_export_blocked_when_unapproved(tmp_path: Path):
    run_meta = {"run_id": "RUN-1", "rfp_filename": "test.docx"}
    drafts = [
        {
            "section_id": "SEC-01",
            "section_title": "Executive Summary",
            "draft_markdown": "Grounded text [DOC-WIN-001].",
            "citations": [],
            "gaps": [],
            "confidence_score": 0.9,
            "approval_tier": "tier_1_standard",
            "review_status": "pending",
        }
    ]
    with pytest.raises(PermissionError):
        export_to_docx(run_meta=run_meta, section_drafts=drafts, output_path=tmp_path / "out.docx")
    with pytest.raises(PermissionError):
        export_to_pdf(run_meta=run_meta, section_drafts=drafts, output_path=tmp_path / "out.pdf")

    drafts[0]["review_status"] = "revision_requested"
    with pytest.raises(PermissionError):
        export_to_docx(run_meta=run_meta, section_drafts=drafts, output_path=tmp_path / "out.docx")


def test_export_succeeds_when_approved(tmp_path: Path):
    run_meta = {
        "run_id": "RUN-1",
        "rfp_filename": "test.docx",
        "client_name": "Horizon Trust Bank",
        "user_team_scope": "cloud",
        "user_clearance": "INTERNAL",
    }
    drafts = [
        {
            "section_id": "SEC-01",
            "section_title": "Executive Summary",
            "draft_markdown": "We propose a multi-region cloud landing zone [TN-WIN-001].",
            "citations": [
                {
                    "doc_id": "TN-WIN-001",
                    "source_filename": "win_01_crestline_bank_cloud.docx",
                    "doc_type": "past_win",
                    "relevant_excerpt": "multi-region landing zone",
                }
            ],
            "gaps": ["Confirm final regional SLA credit cap."],
            "confidence_score": 0.85,
            "approval_tier": "tier_2_lead",
            "guardrail_passed": True,
            "override_approved": False,
            "review_status": "approved",
            "version": 1,
        },
        {
            "section_id": "SEC-02",
            "section_title": "Rejected Section",
            "draft_markdown": "REJECTED_CONTENT_SHOULD_NOT_APPEAR",
            "citations": [],
            "gaps": [],
            "confidence_score": 0.5,
            "approval_tier": "tier_2_lead",
            "guardrail_passed": True,
            "override_approved": False,
            "review_status": "rejected",
            "version": 1,
        },
        {
            "section_id": "SEC-04",
            "section_title": "Blocked Unoverridden Section",
            "draft_markdown": "BLOCKED_CONTENT_SHOULD_NOT_APPEAR",
            "citations": [],
            "gaps": [],
            "confidence_score": 0.5,
            "approval_tier": "tier_3_executive",
            "guardrail_passed": False,
            "override_approved": False,
            "review_status": "approved",
            "version": 1,
        },
    ]
    docx_out = export_to_docx(
        run_meta=run_meta, section_drafts=drafts, output_path=tmp_path / "out.docx"
    )
    pdf_out = export_to_pdf(
        run_meta=run_meta, section_drafts=drafts, output_path=tmp_path / "out.pdf"
    )
    md_out = export_to_markdown(
        run_meta=run_meta, section_drafts=drafts, output_path=tmp_path / "out.md"
    )
    docx_text = load_docx_text(docx_out)
    pdf_text = load_document_text(pdf_out)
    md_text = md_out.read_text(encoding="utf-8")

    for txt in (docx_text, pdf_text, md_text):
        assert "Horizon Trust Bank" in txt
        assert "SEC-01" in txt
        assert "REJECTED_CONTENT_SHOULD_NOT_APPEAR" not in txt
        assert "BLOCKED_CONTENT_SHOULD_NOT_APPEAR" not in txt
