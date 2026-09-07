from typing import Any


class EvidenceBuilder:

    def __init__(
        self,
        max_text_length: int = 1500
    ):

        self.max_text_length = (
            max_text_length
        )

    # ---------------------------------
    # Build one evidence item
    # ---------------------------------

    def build_item(
        self,
        result: dict[str, Any],
        rank: int
    ):

        payload = result.get(
            "payload",
            {}
        )

        graph = result.get(
            "graph_context"
        )

        source = None

        if graph:

            source = graph.get(
                "source"
            )

        # -----------------------------
        # Prefer graph metadata
        # -----------------------------

        title = (
            source.get("paper_title")
            if source
            else payload.get("title")
        )

        doi = (
            source.get("doi")
            if source
            else payload.get("doi")
        )

        section = (
            source.get("section_name")
            if source
            else payload.get("section")
        )

        chunk_id = result.get(
            "chunk_id"
        )

        text = payload.get(
            "text",
            ""
        )

        # -----------------------------
        # Related graph chunks
        # -----------------------------

        related_chunks = []

        if graph:

            for chunk in graph.get(
                "related_chunks",
                []
            ):

                related_chunks.append({

                    "chunk_id":
                        chunk.get(
                            "chunk_id"
                        ),

                    "chunk_number":
                        chunk.get(
                            "chunk_number"
                        ),

                    "section":
                        chunk.get(
                            "section"
                        ),

                    "text":
                        chunk.get(
                            "text",
                            ""
                        )[
                            :self.max_text_length
                        ]
                })

        # -----------------------------
        # Evidence object
        # -----------------------------

        return {

            "rank": rank,

            "chunk_id":
                chunk_id,

            "paper": {

                "title":
                    title,

                "doi":
                    doi,

                "year":
                    (
                        source.get(
                            "year"
                        )
                        if source
                        else payload.get(
                            "publication_year"
                        )
                    )
            },

            "section":
                section,

            "text":
                text[
                    :self.max_text_length
                ],

            "retrieval": {

                "reranker_score":
                    result.get(
                        "reranker_score"
                    ),

                "rrf_score":
                    result.get(
                        "rrf_score"
                    ),

                "dense_rank":
                    result.get(
                        "dense_rank"
                    ),

                "bm25_rank":
                    result.get(
                        "sparse_rank"
                    )
            },

            "graph": {

                "related_chunks":
                    related_chunks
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

            "query":
                query,

            "evidence_count":
                len(evidence),

            "evidence":
                evidence
        }