from backend.graph.graph_retriever import (
    GraphRetriever
)


CHUNK_ID = (
    "b9740e63-392c-490a-9498-6e9ece9144d4"
    "_chunk_30"
)


if __name__ == "__main__":

    print(
        "\n================================"
    )

    print(
        "       GRAPH RETRIEVAL"
    )

    print(
        "================================"
    )

    retriever = GraphRetriever()

    result = retriever.retrieve(
        chunk_id=CHUNK_ID,
        neighbor_limit=5
    )

    if result is None:

        print(
            "\nChunk not found in Neo4j."
        )

    else:

        source = result[
            "source"
        ]

        print(
            "\n========== SOURCE =========="
        )

        print(
            "Paper:",
            source[
                "paper_title"
            ]
        )

        print(
            "DOI:",
            source[
                "doi"
            ]
        )

        print(
            "Section:",
            source[
                "section_name"
            ]
        )

        print(
            "Chunk:",
            source[
                "chunk_number"
            ]
        )

        print(
            "\nSource text:"
        )

        print(
            source[
                "chunk_text"
            ][:1000]
        )

        print(
            "\n========== RELATED CHUNKS =========="
        )

        for item in result[
            "related_chunks"
        ]:

            print(
                "\nChunk:",
                item[
                    "chunk_number"
                ]
            )

            print(
                "Section:",
                item[
                    "section"
                ]
            )

            print(
                "Text:",
                item[
                    "text"
                ][:300]
            )

        print(
            "\n========== PAPER =========="
        )

        paper = result[
            "paper"
        ]

        print(
            "Title:",
            paper[
                "title"
            ]
        )

        print(
            "DOI:",
            paper[
                "doi"
            ]
        )

        print(
            "Year:",
            paper[
                "year"
            ]
        )

    retriever.close()