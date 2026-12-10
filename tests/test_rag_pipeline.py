"""Tests for complete RAG pipeline: ingestion deduplication, persistence, filters, and traceability."""

from __future__ import annotations

from pathlib import Path

from langchain_core.embeddings import FakeEmbeddings

from rfpilot.ingestion.indexer import index_synthetic_kb
from rfpilot.storage.chroma_store import ChromaKnowledgeStore
from rfpilot.storage.sqlite_store import SQLiteStore


def _seed_temp_rag(tmp_path: Path) -> tuple[SQLiteStore, ChromaKnowledgeStore]:
    sql = SQLiteStore(db_path=tmp_path / "rag.db")
    chroma = ChromaKnowledgeStore(
        persist_dir=tmp_path / "chroma",
        collection_name="test_rag_col",
        embeddings=FakeEmbeddings(size=64),
    )
    index_synthetic_kb(sqlite_store=sql, chroma_store=chroma)
    return sql, chroma


def test_ingestion_deduplication_and_persistence(tmp_path: Path):
    sql, chroma = _seed_temp_rag(tmp_path)
    initial_chunks = chroma.count_chunks()
    assert initial_chunks >= 18

    # Second run without changes must deduplicate (skip all 18)
    second_run = index_synthetic_kb(sqlite_store=sql, chroma_store=chroma)
    assert all(r["status"] == "skipped_duplicate" for r in second_run)
    assert chroma.count_chunks() == initial_chunks

    # Re-open persistent ChromaDB collection from disk
    reopened = ChromaKnowledgeStore(
        persist_dir=tmp_path / "chroma",
        collection_name="test_rag_col",
        embeddings=FakeEmbeddings(size=64),
    )
    assert reopened.count_chunks() == initial_chunks


def test_rag_metadata_filters_and_source_traceability(tmp_path: Path):
    _, chroma = _seed_temp_rag(tmp_path)

    # Filter by document_type='past_win', outcome='won', industry='financial_services', scope='cloud'
    hits = chroma.query_with_governance(
        query="multi-region cloud landing zone Kubernetes Terraform",
        max_confidentiality="INTERNAL",
        team_scope="cloud",
        doc_types=["past_win"],
        outcome="won",
        industry="financial_services",
        section_type="technical_architecture",
        top_k=3,
    )
    assert len(hits) >= 1
    for h in hits:
        assert h.doc_id == "TN-WIN-001"
        assert h.source_filename == "win_01_crestline_bank_cloud.docx"
        assert h.chunk_id.startswith("TN-WIN-001__chunk_")
        assert h.page_number == "N/A"
        assert h.approval_tier == "PUBLIC"
        assert 0.0 <= h.similarity_score <= 1.0

    # PDF document must return integer 1-based page_number
    pdf_hits = chroma.query_with_governance(
        query="ISO 27001 SOC 2 Type II CMEK",
        max_confidentiality="PUBLIC",
        team_scope="all",
        doc_types=["security_compliance"],
        top_k=2,
    )
    assert len(pdf_hits) >= 1
    assert pdf_hits[0].doc_id == "TN-SEC-001"
    assert isinstance(pdf_hits[0].page_number, int)
    assert pdf_hits[0].page_number >= 1


def test_restricted_documents_blocked_for_unauthorized_users(tmp_path: Path):
    _, chroma = _seed_temp_rag(tmp_path)

    # PUBLIC user must not see INTERNAL or RESTRICTED docs
    pub_hits = chroma.query_with_governance(
        query="rate card $165/hr margin floor FedRAMP High",
        max_confidentiality="PUBLIC",
        team_scope="all",
        top_k=10,
    )
    assert all(h.approval_tier == "PUBLIC" for h in pub_hits)
    assert "TN-CAP-003" not in {h.doc_id for h in pub_hits}
    assert "TN-SEC-002" not in {h.doc_id for h in pub_hits}

    # RESTRICTED user CAN access RESTRICTED docs
    rest_hits = chroma.query_with_governance(
        query="rate card $165/hr margin floor",
        max_confidentiality="RESTRICTED",
        team_scope="all",
        doc_types=["capability"],
        top_k=10,
    )
    assert "TN-CAP-003" in {h.doc_id for h in rest_hits}
