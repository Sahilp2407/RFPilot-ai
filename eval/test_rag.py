"""Simple CLI script to test the RAG pipeline against the real TechNova ChromaDB collection."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rfpilot.ingestion.indexer import index_synthetic_kb
from rfpilot.storage.chroma_store import ChromaKnowledgeStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Test RFPilot RAG retrieval on TechNova KB")
    parser.add_argument("question", nargs="?", help="Question or RFP requirement to query")
    parser.add_argument("--section", default="all", help="Section type filter")
    parser.add_argument("--scope", default="all", help="Team scope (cloud, data_ai, cybersecurity, erp, all)")
    parser.add_argument("--clearance", default="INTERNAL", help="User clearance (PUBLIC, INTERNAL, RESTRICTED)")
    parser.add_argument("--industry", default="all", help="Industry filter")
    parser.add_argument("--doc-type", default=None, help="Document type filter")
    parser.add_argument("--outcome", default=None, help="Outcome filter (won, lost, na)")
    parser.add_argument("--top-k", type=int, default=4, help="Number of chunks to retrieve")
    parser.add_argument("--seed", action="store_true", help="Seed/sync synthetic KB before querying")
    args = parser.parse_args()

    if args.seed:
        res = index_synthetic_kb()
        indexed = sum(1 for r in res if r["status"] == "indexed")
        skipped = sum(1 for r in res if r["status"] == "skipped_duplicate")
        print(f"KB Sync: {indexed} indexed, {skipped} deduplicated/skipped.")

    question = args.question or input("Enter RFP question: ").strip()
    if not question:
        print("No question provided.")
        return

    store = ChromaKnowledgeStore()
    results = store.query_with_governance(
        query=question,
        max_confidentiality=args.clearance,
        team_scope=args.scope,
        doc_types=[args.doc_type] if args.doc_type else None,
        section_type=args.section,
        outcome=args.outcome,
        industry=args.industry,
        top_k=args.top_k,
    )

    print(f"\nQuery: {question}")
    print(f"Filters: clearance<={args.clearance}, scope={args.scope}, section={args.section}, top_k={args.top_k}")
    print(f"Retrieved {len(results)} chunk(s):\n" + "-" * 80)
    for i, chunk in enumerate(results, start=1):
        print(
            f"[{i}] Document ID: {chunk.doc_id} | File: {chunk.source_filename} | "
            f"Page: {chunk.page_number} | Chunk ID: {chunk.chunk_id}"
        )
        print(
            f"    Type: {chunk.doc_type} | Section: {chunk.section_type} | Outcome: {chunk.outcome} | "
            f"Approval Tier: {chunk.approval_tier} | Relevance: {chunk.similarity_score}"
        )
        print(f"    Excerpt: {chunk.content[:300].replace(chr(10), ' ')}...\n")


if __name__ == "__main__":
    main()
