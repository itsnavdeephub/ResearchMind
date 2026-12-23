from backend.retrieval.bm25 import BM25Retriever


EMBEDDINGS_FILE = (
    "data/embeddings/"
    "b9740e63-392c-490a-9498-6e9ece9144d4"
    "_embeddings.json"
)


if __name__ == "__main__":

    retriever = BM25Retriever(
        EMBEDDINGS_FILE
    )

    query = (
        "density functional theory "
        "drug design"
    )

    results = retriever.search(
        query=query,
        top_k=5
    )

    print(
        "\n================================"
    )

    print(
        "          BM25 SEARCH"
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

    for rank, result in enumerate(
        results,
        start=1
    ):

        chunk = result["chunk"]

        print(
            f"\n========== RESULT {rank} =========="
        )

        print(
            "BM25 Score:",
            round(
                result["score"],
                4
            )
        )

        print(
            "Title:",
            chunk.get(
                "title"
            )
        )

        print(
            "DOI:",
            chunk.get(
                "doi"
            )
        )

        print(
            "Section:",
            chunk.get(
                "section"
            )
        )

        print(
            "Chunk:",
            chunk.get(
                "chunk_number"
            )
        )

        print(
            "\nText:"
        )

        print(
            chunk.get(
                "text",
                ""
            )[:1000]
        )