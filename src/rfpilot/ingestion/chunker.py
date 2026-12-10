"""Section-aware document splitting using LangChain text splitters."""

from __future__ import annotations

import re

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from rfpilot.ingestion.loaders import PageSegment
from rfpilot.schemas.governance import CONFIDENTIALITY_RANK

_SECTION_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("executive_summary", ("executive summary", "overview", "introduction", "vision", "value proposition")),
    ("security_compliance", ("security", "compliance", "privacy", "gdpr", "hipaa", "soc 2", "iso 27001", "zero trust", "governance")),
    ("technical_architecture", ("architecture", "technical", "infrastructure", "cloud", "data platform", "integration", "api", "ai", "mlops")),
    ("delivery_methodology", ("delivery", "methodology", "agile", "implementation", "roadmap", "timeline", "migration", "sla", "support")),
    ("pricing_commercial", ("pricing", "commercial", "cost", "rate card", "budget", "fees", "licensing")),
    ("team_credentials", ("team", "credentials", "qualifications", "staffing", "leadership", "case study", "experience", "references")),
]

_HEADING_RE = re.compile(r"^(#{1,3}\s+.+|\d+(?:\.\d+)*\s+[A-Z][^\n]{2,80})$", re.MULTILINE)


def classify_section_type(heading_or_text: str) -> str:
    """Classify a heading or short text into a normalized section_type."""
    lower = heading_or_text.lower()
    for section_type, keywords in _SECTION_KEYWORDS:
        if any(kw in lower for kw in keywords):
            return section_type
    return "general"


def split_document_section_aware(
    text: str,
    *,
    base_metadata: dict,
    chunk_size: int = 900,
    chunk_overlap: int = 150,
) -> list[Document]:
    """Split text along heading boundaries first, then apply RecursiveCharacterTextSplitter."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    matches = list(_HEADING_RE.finditer(text))
    sections: list[tuple[str, str]] = []
    if not matches:
        sections.append(("General", text))
    else:
        if matches[0].start() > 0:
            preamble = text[: matches[0].start()].strip()
            if preamble:
                sections.append(("Overview", preamble))
        for i, match in enumerate(matches):
            heading = match.group(0).lstrip("#").strip()
            start = match.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            body = text[start:end].strip()
            if body:
                sections.append((heading, body))

    conf_level = str(base_metadata.get("confidentiality_level", "internal")).lower()
    conf_rank = CONFIDENTIALITY_RANK.get(conf_level, 1)

    doc_id = str(base_metadata.get("doc_id") or base_metadata.get("document_id") or "DOC")
    docs: list[Document] = []
    chunk_idx = 0
    for heading, body in sections:
        sec_type = classify_section_type(heading)
        if sec_type == "general":
            sec_type = classify_section_type(body[:250])

        sub_chunks = splitter.split_text(body)
        for chunk_text in sub_chunks:
            chunk_id = f"{doc_id}__chunk_{chunk_idx}"
            meta = {
                **base_metadata,
                "section_heading": heading[:120],
                "section_type": sec_type,
                "conf_rank": conf_rank,
                "chunk_index": chunk_idx,
                "chunk_id": chunk_id,
            }
            docs.append(Document(page_content=chunk_text, metadata=meta))
            chunk_idx += 1

    return docs


def split_segments_section_aware(
    segments: list[PageSegment],
    *,
    base_metadata: dict,
    chunk_size: int = 900,
    chunk_overlap: int = 150,
) -> list[Document]:
    """Split PageSegments into section-aware chunks while preserving page_number and chunk_id."""
    all_docs: list[Document] = []
    doc_id = str(base_metadata.get("doc_id") or base_metadata.get("document_id") or "DOC")
    running_idx = 0
    for seg in segments:
        seg_meta = {**base_metadata, "page_number": str(seg.page_number or "N/A")}
        seg_docs = split_document_section_aware(
            seg.text,
            base_metadata=seg_meta,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        for d in seg_docs:
            d.metadata["chunk_index"] = running_idx
            d.metadata["chunk_id"] = f"{doc_id}__chunk_{running_idx}"
            running_idx += 1
            all_docs.append(d)
    return all_docs
