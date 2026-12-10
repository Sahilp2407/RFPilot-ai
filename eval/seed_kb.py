"""Seed the synthetic knowledge base into SQLite and ChromaDB."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rfpilot.ingestion.indexer import index_synthetic_kb


def main() -> None:
    results = index_synthetic_kb()
    print(f"Successfully indexed {len(results)} synthetic KB documents:")
    for r in results:
        print(f"  - {r['doc_id']}: {r['filename']} ({r['chunk_count']} chunks)")


if __name__ == "__main__":
    main()
