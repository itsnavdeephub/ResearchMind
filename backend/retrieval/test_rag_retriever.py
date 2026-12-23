from backend.retrieval.rag_retriever import (
    ResearchRetriever
)


EMBEDDINGS_FILE = (
    "data/embeddings/"
    "b9740e63-392c-490a-9498-6e9ece9144d4"
    "_embeddings.json"
)


if __name__ == "__main__":

    query = (
        "What are the major challenges "
        "of quantum mechanics in drug design?"
    )

    print(
        "\n======================================"
    )

    print(
        "     ResearchMind RAG RETRIEVAL"
    )

    print(
        "======================================"
    )

    print(
        "\nQuery:"
    )

    print(
        query
    )

    retriever = ResearchRetriever(
        EMBEDDINGS_FILE
    )

    results = retriever.search(
        query=query,
        candidate_k=20,
        final_k=5
    )

    print(
        "\n======================================"
    )

    print(
        "       FINAL RERANKED RESULTS"
    )

    print(
        "======================================"
    )

    for rank, result in enumerate(
        results,
        start=1
    ):

        payload = result[
            "payload"
        ]

        print(
            f"\n========== RESULT {rank} =========="
        )

        print(
            "Reranker score:",
            round(
                result[
                    "reranker_score"
                ],
                4
            )
        )

        print(
            "RRF score:",
            round(
                result[
                    "rrf_score"
                ],
                6
            )
        )

        print(
            "Dense rank:",
            result[
                "dense_rank"
            ]
        )

        print(
            "BM25 rank:",
            result[
                "sparse_rank"
            ]
        )

        print(
            "Title:",
            payload.get(
                "title"
            )
        )

        print(
            "DOI:",
            payload.get(
                "doi"
            )
        )

        print(
            "Section:",
            payload.get(
                "section"
            )
        )

        print(
            "Chunk:",
            payload.get(
                "chunk_number"
            )
        )

        print(
            "\nText:"
        )

        print(
            payload.get(
                "text",
                ""
            )[:1200]
        )

    retriever.hybrid.qdrant.client.close()