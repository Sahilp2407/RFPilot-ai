"""ChromaDB vector store with section-aware, confidentiality, and team-scope filtering."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import chromadb
from langchain_chroma import Chroma
from langchain_core.documents import Document

from rfpilot.config import get_chroma_collection_name, get_embeddings, get_settings
from rfpilot.schemas.governance import CONFIDENTIALITY_RANK
from rfpilot.schemas.rfp import RetrievedChunk


class ChromaKnowledgeStore:
    """Wrapper around LangChain ChromaDB enforcing governance metadata filters."""

    def __init__(
        self,
        persist_dir: Path | str | None = None,
        collection_name: str | None = None,
        embeddings: Any | None = None,
    ) -> None:
        cfg = get_settings()
        self.persist_dir = Path(persist_dir) if persist_dir else cfg.chroma_dir
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name or get_chroma_collection_name(cfg)
        self.embeddings = embeddings or get_embeddings(cfg)

        self._client = chromadb.PersistentClient(path=str(self.persist_dir))
        self._vectorstore = Chroma(
            client=self._client,
            collection_name=self.collection_name,
            embedding_function=self.embeddings,
        )

    def add_chunks(self, documents: list[Document], ids: list[str] | None = None) -> int:
        """Index LangChain Document chunks into ChromaDB."""
        if not documents:
            return 0
        self._vectorstore.add_documents(documents=documents, ids=ids)
        return len(documents)

    def delete_by_doc_id(self, doc_id: str) -> None:
        """Remove all vector chunks belonging to a specific doc_id."""
        collection = self._client.get_or_create_collection(self.collection_name)
        collection.delete(where={"doc_id": doc_id})

    def count_chunks(self) -> int:
        collection = self._client.get_or_create_collection(self.collection_name)
        return collection.count()

    @staticmethod
    def build_where_filter(
        *,
        max_confidentiality: str = "internal",
        team_scope: str = "all",
        doc_types: list[str] | None = None,
        section_type: str | None = None,
        outcome: str | None = None,
        industry: str | None = None,
    ) -> dict[str, Any]:
        """Build a ChromaDB metadata filter enforcing confidentiality & team scope."""
        max_rank = CONFIDENTIALITY_RANK.get(max_confidentiality, 1)
        clauses: list[dict[str, Any]] = [{"conf_rank": {"$lte": max_rank}}]

        if team_scope and team_scope != "all":
            clauses.append({"team_scope": {"$in": [team_scope, "all"]}})

        if doc_types:
            if len(doc_types) == 1:
                clauses.append({"doc_type": doc_types[0]})
            else:
                clauses.append({"doc_type": {"$in": doc_types}})

        if section_type and section_type != "all":
            clauses.append({"section_type": section_type})

        if outcome and outcome != "all":
            clauses.append({"outcome": outcome})

        if industry and industry != "all":
            clauses.append({"industry": {"$in": [industry, "cross_industry"]}})

        if len(clauses) == 1:
            return clauses[0]
        return {"$and": clauses}

    def query_with_governance(
        self,
        *,
        query: str,
        max_confidentiality: str = "internal",
        team_scope: str = "all",
        doc_types: list[str] | None = None,
        section_type: str | None = None,
        outcome: str | None = None,
        industry: str | None = None,
        top_k: int = 4,
    ) -> list[RetrievedChunk]:
        """Run semantic search with strict confidentiality & team-scope pre-filtering.

        If section_type is specified and yields fewer than top_k results, performs a
        section-agnostic fallback query while keeping all governance filters intact.
        """
        where = self.build_where_filter(
            max_confidentiality=max_confidentiality,
            team_scope=team_scope,
            doc_types=doc_types,
            section_type=section_type,
            outcome=outcome,
            industry=industry,
        )
        results = self._vectorstore.similarity_search_with_score(
            query, k=top_k, filter=where
        )

        # Section-aware fallback: broaden section_type only, never relax governance filters
        if section_type and section_type != "all" and len(results) < top_k:
            fallback_where = self.build_where_filter(
                max_confidentiality=max_confidentiality,
                team_scope=team_scope,
                doc_types=doc_types,
                section_type=None,
                outcome=outcome,
                industry=industry,
            )
            fallback_results = self._vectorstore.similarity_search_with_score(
                query, k=top_k, filter=fallback_where
            )
            seen = {(doc.metadata.get("doc_id"), doc.page_content[:80]) for doc, _ in results}
            for doc, dist in fallback_results:
                key = (doc.metadata.get("doc_id"), doc.page_content[:80])
                if key not in seen and len(results) < top_k:
                    results.append((doc, dist))
                    seen.add(key)

        chunks: list[RetrievedChunk] = []
        for doc, distance in results:
            meta = doc.metadata or {}
            # Convert L2/cosine distance to bounded [0, 1] relevance score
            relevance = 1.0 / (1.0 + max(0.0, float(distance)))
            raw_page = meta.get("page_number")
            page_val: int | str | None = (
                int(raw_page) if isinstance(raw_page, str) and raw_page.isdigit() else raw_page
            )
            chunks.append(
                RetrievedChunk(
                    doc_id=str(meta.get("doc_id", "unknown")),
                    source_filename=str(meta.get("source_filename", "unknown")),
                    doc_type=str(meta.get("doc_type", "unknown")),
                    section_type=str(meta.get("section_type", "general")),
                    page_number=page_val,
                    chunk_id=str(meta.get("chunk_id", f"{meta.get('doc_id', 'doc')}__chunk_{meta.get('chunk_index', 0)}")),
                    outcome=str(meta.get("outcome", "na")),
                    confidentiality_level=str(meta.get("confidentiality_level", "INTERNAL")),
                    team_scope=str(meta.get("team_scope", "all")),
                    approval_tier=str(meta.get("approval_tier", "INTERNAL")),
                    similarity_score=round(relevance, 4),
                    content=doc.page_content,
                )
            )
        return chunks
