from backend.retrieval.graph_rag import (
    GraphRAGRetriever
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
        "       RESEARCHMIND GRAPH RAG"
    )

    print(
        "======================================"
    )

    retriever = GraphRAGRetriever(
        EMBEDDINGS_FILE
    )

    results = retriever.search(
        query=query,
        candidate_k=20,
        final_k=5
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
            "Chunk:",
            result[
                "chunk_id"
            ]
        )

        print(
            "Section:",
            payload.get(
                "section"
            )
        )

        print(
            "\nEvidence:"
        )

        print(
            payload.get(
                "text",
                ""
            )[:800]
        )

        graph = result.get(
            "graph_context"
        )

        if graph:

            source = graph[
                "source"
            ]

            print(
                "\nGraph context:"
            )

            print(
                "Paper:",
                source[
                    "paper_title"
                ]
            )

            print(
                "Section:",
                source[
                    "section_name"
                ]
            )

            print(
                "Related chunks:",
                len(
                    graph[
                        "related_chunks"
                    ]
                )
            )

    retriever.close()