"""Unit tests for PDF/DOCX loaders, section-aware chunking, and Phase 2 library validation."""

from __future__ import annotations

import json
from pathlib import Path

from eval.generate_samples import generate_all_sample_rfps
from eval.generate_technova_library import generate_technova_library
from rfpilot.ingestion.chunker import classify_section_type, split_document_section_aware
from rfpilot.ingestion.loaders import load_document_text

REQUIRED_META_FIELDS = {
    "document_id",
    "title",
    "document_type",
    "industry",
    "technologies",
    "outcome",
    "approval_tier",
    "team_scope",
    "allowed_sections",
    "source_file",
}


def test_classify_section_type():
    assert classify_section_type("2. Security & Compliance Controls") == "security_compliance"
    assert classify_section_type("Technical Architecture & Cloud") == "technical_architecture"
    assert classify_section_type("4. Pricing & Commercial Terms") == "pricing_commercial"


def test_split_document_section_aware():
    text = (
        "# Executive Summary\nWe propose a cloud migration.\n\n"
        "# Security & Compliance\nISO 27001 and SOC 2 Type II are enforced."
    )
    chunks = split_document_section_aware(
        text,
        base_metadata={
            "doc_id": "TN-TEST-1",
            "confidentiality_level": "INTERNAL",
            "team_scope": "cloud",
        },
    )
    assert len(chunks) >= 2
    assert chunks[0].metadata["section_type"] == "executive_summary"
    assert chunks[1].metadata["section_type"] == "security_compliance"
    assert chunks[0].metadata["conf_rank"] == 1


def test_sample_rfps_load_pdf_and_docx(tmp_path: Path):
    files = generate_all_sample_rfps(tmp_path)
    assert len(files) == 5
    for f in files:
        text = load_document_text(f)
        assert len(text) > 100


def test_technova_library_generation_and_parsing(tmp_path: Path):
    created = generate_technova_library(tmp_path)
    assert len(created) == 18

    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    docs = manifest["documents"]
    assert len(docs) == 18

    for entry in docs:
        assert REQUIRED_META_FIELDS.issubset(entry.keys())
        doc_path = tmp_path / entry["source_file"]
        assert doc_path.exists()
        parsed_text = load_document_text(doc_path)
        assert len(parsed_text.strip()) > 120
