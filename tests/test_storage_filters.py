"""Tests for SQLite persistence and ChromaDB approval-tier/team-scope filtering."""

from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document
from langchain_core.embeddings import FakeEmbeddings

from rfpilot.schemas.governance import AuditLogEntry, can_user_access_tier
from rfpilot.storage.chroma_store import ChromaKnowledgeStore
from rfpilot.storage.sqlite_store import SQLiteStore


def test_approval_tier_policy():
    assert can_user_access_tier("PUBLIC", "PUBLIC") is True
    assert can_user_access_tier("PUBLIC", "INTERNAL") is False
    assert can_user_access_tier("INTERNAL", "INTERNAL") is True
    assert can_user_access_tier("INTERNAL", "RESTRICTED") is False
    assert can_user_access_tier("RESTRICTED", "RESTRICTED") is True


def test_sqlite_crud_and_audit(tmp_path: Path):
    sql = SQLiteStore(db_path=tmp_path / "test.db")
    sql.register_document(
        doc_id="TN-CAP-001",
        filename="cap.docx",
        doc_type="capability",
        title="Test Cap",
        technologies=["AWS", "Terraform"],
        team_scope="cloud",
        confidentiality_level="PUBLIC",
        approval_tier="PUBLIC",
        allowed_sections=["technical_architecture"],
        source_file="capabilities/cap.docx",
        chunk_count=2,
    )
    docs = sql.list_documents()
    assert len(docs) == 1
    assert docs[0]["doc_id"] == "TN-CAP-001"

    sql.log_audit(
        AuditLogEntry(run_id="RUN-1", actor="tester", action="TEST_EVENT", severity="INFO")
    )
    logs = sql.get_audit_logs(run_id="RUN-1")
    assert len(logs) == 1
    assert logs[0]["action"] == "TEST_EVENT"


def test_chroma_confidentiality_and_scope_filters(tmp_path: Path):
    store = ChromaKnowledgeStore(
        persist_dir=tmp_path / "chroma",
        collection_name="test_gov_col",
        embeddings=FakeEmbeddings(size=32),
    )
    docs = [
        Document(
            page_content="Public cloud landing zone capability.",
            metadata={
                "doc_id": "TN-PUB",
                "source_filename": "pub.docx",
                "doc_type": "capability",
                "section_type": "technical_architecture",
                "team_scope": "cloud",
                "confidentiality_level": "PUBLIC",
                "conf_rank": 0,
                "outcome": "na",
                "approval_tier": "PUBLIC",
            },
        ),
        Document(
            page_content="Restricted executive margin rate card $165/hr.",
            metadata={
                "doc_id": "TN-REST",
                "source_filename": "restricted.docx",
                "doc_type": "capability",
                "section_type": "pricing_commercial",
                "team_scope": "all",
                "confidentiality_level": "RESTRICTED",
                "conf_rank": 2,
                "outcome": "na",
                "approval_tier": "RESTRICTED",
            },
        ),
        Document(
            page_content="ERP SAP S/4HANA capability.",
            metadata={
                "doc_id": "TN-ERP",
                "source_filename": "erp.docx",
                "doc_type": "capability",
                "section_type": "delivery_methodology",
                "team_scope": "erp",
                "confidentiality_level": "INTERNAL",
                "conf_rank": 1,
                "outcome": "na",
                "approval_tier": "INTERNAL",
            },
        ),
    ]
    store.add_chunks(docs, ids=["c1", "c2", "c3"])

    # Clearance='INTERNAL' and scope='cloud' must NOT see TN-REST or TN-ERP
    hits = store.query_with_governance(
        query="cloud landing zone rate card SAP",
        max_confidentiality="INTERNAL",
        team_scope="cloud",
        top_k=5,
    )
    hit_ids = {h.doc_id for h in hits}
    assert "TN-PUB" in hit_ids
    assert "TN-REST" not in hit_ids
    assert "TN-ERP" not in hit_ids
