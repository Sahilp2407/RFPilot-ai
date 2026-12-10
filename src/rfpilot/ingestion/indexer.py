"""End-to-end document indexing into SQLite and ChromaDB with deduplication."""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from pathlib import Path
from typing import Any

from rfpilot.config import get_settings
from rfpilot.ingestion.chunker import split_segments_section_aware
from rfpilot.ingestion.loaders import load_document_segments
from rfpilot.schemas.governance import AuditLogEntry
from rfpilot.storage.chroma_store import ChromaKnowledgeStore
from rfpilot.storage.sqlite_store import SQLiteStore

logger = logging.getLogger("rfpilot.ingestion")


def _compute_doc_hash(file_path: Path, metadata: dict[str, Any]) -> str:
    h = hashlib.sha256()
    h.update(file_path.read_bytes())
    h.update(json.dumps(metadata, sort_keys=True).encode("utf-8"))
    return h.hexdigest()


def index_document_file(
    *,
    file_path: Path | str,
    doc_type: str,
    title: str,
    industry: str = "cross_industry",
    technologies: list[str] | None = None,
    team_scope: str = "all",
    confidentiality_level: str = "INTERNAL",
    outcome: str = "na",
    approval_tier: str = "INTERNAL",
    allowed_sections: list[str] | None = None,
    source_file: str = "",
    is_synthetic: bool = True,
    doc_id: str | None = None,
    force: bool = False,
    sqlite_store: SQLiteStore | None = None,
    chroma_store: ChromaKnowledgeStore | None = None,
) -> dict[str, Any]:
    """Load, split, deduplicate, and index a document into ChromaDB and SQLite."""
    path = Path(file_path)
    assigned_id = doc_id or f"TN-{uuid.uuid4().hex[:8].upper()}"

    base_meta = {
        "doc_id": assigned_id,
        "document_id": assigned_id,
        "source_filename": path.name,
        "source_file": source_file or path.name,
        "doc_type": doc_type,
        "document_type": doc_type,
        "title": title,
        "industry": industry,
        "technologies": ", ".join(technologies or []),
        "team_scope": team_scope,
        "confidentiality_level": confidentiality_level,
        "outcome": outcome,
        "approval_tier": approval_tier,
        "allowed_sections": ", ".join(allowed_sections or []),
        "is_synthetic": is_synthetic,
    }

    sql = sqlite_store or SQLiteStore()
    chroma = chroma_store or ChromaKnowledgeStore()

    content_hash = _compute_doc_hash(path, base_meta)
    existing = sql.get_document(assigned_id)
    if not force and existing and existing.get("content_hash") == content_hash:
        logger.info("Skipping duplicate/unchanged document %s (%s)", assigned_id, path.name)
        return {
            "doc_id": assigned_id,
            "filename": path.name,
            "chunk_count": existing.get("chunk_count", 0),
            "status": "skipped_duplicate",
        }

    segments = load_document_segments(path)
    chunks = split_segments_section_aware(segments, base_metadata=base_meta)

    chroma.delete_by_doc_id(assigned_id)
    chunk_ids = [c.metadata["chunk_id"] for c in chunks]
    chroma.add_chunks(chunks, ids=chunk_ids)

    sql.register_document(
        doc_id=assigned_id,
        filename=path.name,
        doc_type=doc_type,
        title=title,
        industry=industry,
        technologies=technologies,
        team_scope=team_scope,
        confidentiality_level=confidentiality_level,
        outcome=outcome,
        approval_tier=approval_tier,
        allowed_sections=allowed_sections,
        source_file=source_file or path.name,
        content_hash=content_hash,
        is_synthetic=is_synthetic,
        chunk_count=len(chunks),
    )
    sql.log_audit(
        AuditLogEntry(
            actor="indexer",
            action="INDEX_DOCUMENT",
            severity="INFO",
            details={
                "doc_id": assigned_id,
                "filename": path.name,
                "doc_type": doc_type,
                "team_scope": team_scope,
                "approval_tier": approval_tier,
                "chunk_count": len(chunks),
            },
        )
    )
    logger.info("Indexed %s (%s) -> %d chunks", assigned_id, path.name, len(chunks))
    return {
        "doc_id": assigned_id,
        "filename": path.name,
        "chunk_count": len(chunks),
        "status": "indexed",
    }


def index_synthetic_kb(
    *,
    kb_dir: Path | None = None,
    force: bool = False,
    sqlite_store: SQLiteStore | None = None,
    chroma_store: ChromaKnowledgeStore | None = None,
) -> list[dict[str, Any]]:
    """Seed all synthetic demonstration documents defined in manifest.json."""
    root = kb_dir or get_settings().synthetic_kb_dir
    manifest_path = root / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Synthetic KB manifest not found: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    sql = sqlite_store or SQLiteStore()
    chroma = chroma_store or ChromaKnowledgeStore()

    results: list[dict[str, Any]] = []
    for item in manifest.get("documents", []):
        rel_path = item.get("source_file") or item.get("relative_path")
        doc_path = root / rel_path
        tier = item.get("approval_tier", "INTERNAL")
        res = index_document_file(
            file_path=doc_path,
            doc_id=item.get("document_id") or item.get("doc_id"),
            doc_type=item.get("document_type") or item.get("doc_type"),
            title=item["title"],
            industry=item.get("industry", "cross_industry"),
            technologies=item.get("technologies", []),
            team_scope=item.get("team_scope", "all"),
            confidentiality_level=item.get("confidentiality_level", tier),
            outcome=item.get("outcome", "na"),
            approval_tier=tier,
            allowed_sections=item.get("allowed_sections", []),
            source_file=rel_path,
            is_synthetic=True,
            force=force,
            sqlite_store=sql,
            chroma_store=chroma,
        )
        results.append(res)
    return results
