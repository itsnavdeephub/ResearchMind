from typing import Any


class EvidenceBuilder:

    def __init__(
        self,
        max_text_length: int = 1500
    ):
        self.max_text_length = max_text_length

    # ---------------------------------
    # Build one evidence item
    # ---------------------------------

    def build_item(
        self,
        result: dict[str, Any],
        rank: int
    ):
        # Current retrieval results use a flat structure.
        # Keep payload support for compatibility with older results.
        payload = result.get("payload", {})

        if not isinstance(payload, dict):
            payload = {}

        graph = result.get("graph_context")

        source = None

        if graph:
            source = graph.get("source")

        if not isinstance(source, dict):
            source = None

        # -----------------------------
        # Prefer graph metadata
        # -----------------------------

        title = (
            source.get("paper_title")
            if source and source.get("paper_title")
            else result.get("title", payload.get("title"))
        )

        doi = (
            source.get("doi")
            if source and source.get("doi")
            else result.get("doi", payload.get("doi"))
        )

        section = (
            source.get("section_name")
            if source and source.get("section_name")
            else result.get("section", payload.get("section"))
        )

        year = (
            source.get("year")
            if source and source.get("year")
            else result.get(
                "publication_year",
                payload.get("publication_year")
            )
        )

        chunk_id = result.get(
            "chunk_id",
            payload.get("chunk_id")
        )

        text = result.get(
            "text",
            payload.get("text", "")
        )

        if not isinstance(text, str):
            text = str(text or "")

        # -----------------------------
        # Related graph chunks
        # -----------------------------

        related_chunks = []

        if graph:
            for chunk in graph.get("related_chunks", []):
                related_chunks.append({
                    "chunk_id": chunk.get("chunk_id"),
                    "chunk_number": chunk.get("chunk_number"),
                    "section": chunk.get("section"),
                    "text": (
                        chunk.get("text", "")
                        [:self.max_text_length]
                    )
                })

        # -----------------------------
        # Evidence object
        # -----------------------------

        return {
            "rank": rank,

            "chunk_id": chunk_id,

            "paper": {
                "title": title,
                "doi": doi,
                "year": year
            },

            "section": section,

            "text": text[:self.max_text_length],

            "retrieval": {
                "reranker_score": result.get(
                    "reranker_score"
                ),

                "rrf_score": result.get(
                    "rrf_score"
                ),

                "dense_rank": result.get(
                    "dense_rank"
                ),

                "bm25_rank": result.get(
                    "bm25_rank",
                    result.get("sparse_rank")
                )
            },

            "graph": {
                "related_chunks": related_chunks
            }
        }

    # ---------------------------------
    # Build complete evidence package
    # ---------------------------------

    def build(
        self,
        query: str,
        results: list[dict]
    ):
        evidence = []

        for rank, result in enumerate(
            results,
            start=1
        ):
            evidence.append(
                self.build_item(
                    result=result,
                    rank=rank
                )
            )

        return {
            "query": query,
            "evidence_count": len(evidence),
            "evidence": evidence
        }
