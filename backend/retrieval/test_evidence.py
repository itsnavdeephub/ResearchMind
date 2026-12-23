import json

from backend.retrieval.research_retriever import (
    ResearchEvidenceRetriever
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

    retriever = (
        ResearchEvidenceRetriever(
            EMBEDDINGS_FILE
        )
    )

    evidence = retriever.retrieve(
        query=query,
        candidate_k=20,
        final_k=5
    )

    print(
        "\n================================"
    )

    print(
        "       UNIFIED EVIDENCE"
    )

    print(
        "================================"
    )

    print(
        json.dumps(
            evidence,
            indent=2,
            ensure_ascii=False
        )
    )

    retriever.close()