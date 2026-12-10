"""PDF, DOCX, and Markdown/Text document loaders with page-level tracking."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from docx import Document as DocxDocument
from langchain_community.document_loaders import PyPDFLoader


@dataclass
class PageSegment:
    """Represents a loaded text segment with optional 1-based page number."""

    text: str
    page_number: int | str | None = None


def load_pdf_segments(file_path: Path) -> list[PageSegment]:
    """Extract per-page text segments from a PDF using LangChain PyPDFLoader."""
    loader = PyPDFLoader(str(file_path))
    pages = loader.load()
    segments: list[PageSegment] = []
    for idx, page in enumerate(pages, start=1):
        text = (page.page_content or "").strip()
        if text:
            page_num = page.metadata.get("page", idx - 1)
            segments.append(PageSegment(text=text, page_number=int(page_num) + 1))
    return segments


def load_pdf_text(file_path: Path) -> str:
    """Extract full text from a PDF file using LangChain PyPDFLoader."""
    segments = load_pdf_segments(file_path)
    return "\n\n".join(f"--- Page {s.page_number} ---\n{s.text}" for s in segments)


def load_docx_text(file_path: Path) -> str:
    """Extract structured text from a DOCX file, preserving heading markers."""
    doc = DocxDocument(str(file_path))
    lines: list[str] = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style_name = (para.style.name or "").lower() if para.style else ""
        if "heading 1" in style_name or style_name == "title":
            lines.append(f"# {text}")
        elif "heading 2" in style_name:
            lines.append(f"## {text}")
        elif "heading 3" in style_name:
            lines.append(f"### {text}")
        else:
            lines.append(text)

    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells]
            if any(cells):
                lines.append(" | ".join(cells))

    return "\n\n".join(lines)


def load_document_segments(file_path: Path | str) -> list[PageSegment]:
    """Load document as PageSegments preserving PDF page numbers."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Document not found: {path}")

    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return load_pdf_segments(path)
    if suffix == ".docx":
        return [PageSegment(text=load_docx_text(path), page_number="N/A")]
    if suffix in {".md", ".txt"}:
        return [PageSegment(text=path.read_text(encoding="utf-8"), page_number="N/A")]

    raise ValueError(f"Unsupported document format: {suffix}. Expected .pdf, .docx, .md, or .txt.")


def load_document_text(file_path: Path | str) -> str:
    """Load full text from PDF, DOCX, Markdown, or TXT files."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Document not found: {path}")

    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return load_pdf_text(path)
    if suffix == ".docx":
        return load_docx_text(path)
    if suffix in {".md", ".txt"}:
        return path.read_text(encoding="utf-8")

    raise ValueError(f"Unsupported document format: {suffix}. Expected .pdf, .docx, .md, or .txt.")
