from backend.retrieval.embeddings import BGEEmbedder
from backend.database.qdrant_db import QdrantDatabase


class SemanticRetriever:

    def __init__(self):

        print("Loading BGE-M3...")

        self.embedder = BGEEmbedder()

        print("Connecting to Qdrant...")

        self.database = QdrantDatabase()

    def search(
        self,
        query: str,
        top_k: int = 5
    ):

        # -----------------------------
        # Generate query embedding
        # -----------------------------

        query_vector = (
            self.embedder.encode_query(
                query
            )
        )

        # -----------------------------
        # Search Qdrant
        # -----------------------------

        results = self.database.search(
            query_vector=query_vector,
            limit=top_k
        )

        return results


def display_results(
    query: str,
    results
):

    print(
        "\n================================"
    )

    print(
        "        SEMANTIC SEARCH"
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

    print(
        "\nRetrieved chunks:"
    )

    for rank, result in enumerate(
        results,
        start=1
    ):

        payload = result.payload

        print(
            f"\n========== RESULT {rank} =========="
        )

        print(
            "Score:",
            round(
                result.score,
                4
            )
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
            )[:1000]
        )


if __name__ == "__main__":

    query = (
        "What are the major challenges "
        "of quantum mechanics in drug design?"
    )

    retriever = SemanticRetriever()

    results = retriever.search(
        query=query,
        top_k=5
    )

    display_results(
        query,
        results
    )

    try:
        retriever.database.close()
    except Exception:
        pass