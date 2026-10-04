from backend.retrieval.hybrid_retriever import (
    HybridRetriever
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
        "\n================================"
    )

    print(
        "      HYBRID RAG RETRIEVAL"
    )

    print(
        "================================"
    )

    print(
        "\nQuery:"
    )

    print(
        query
    )

    retriever = HybridRetriever(
        EMBEDDINGS_FILE
    )

    results = retriever.search(
        query=query,
        dense_top_k=10,
        sparse_top_k=10,
        final_top_k=5
    )

    print(
        "\n================================"
    )

    print(
        "       FINAL HYBRID RESULTS"
    )

    print(
        "================================"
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
            "RRF Score:",
            round(
                result["rrf_score"],
                6
            )
        )

        print(
            "Dense Rank:",
            result["dense_rank"]
        )

        print(
            "BM25 Rank:",
            result["sparse_rank"]
        )

        print(
            "Dense Score:",
            round(
                result["dense_score"],
                4
            )
        )

        print(
            "BM25 Score:",
            round(
                result["sparse_score"],
                4
            )
        )

        print(
            "Chunk ID:",
            result["chunk_id"]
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
            "\nText:"
        )

        print(
            payload.get(
                "text",
                ""
            )[:1000]
        )

    retriever.qdrant.client.close()