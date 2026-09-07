import json
from pathlib import Path

from backend.database.qdrant_db import QdrantDatabase


EMBEDDINGS_DIR = Path(
    "data/embeddings"
)

DOCUMENT_ID = (
    "b9740e63-392c-490a-9498-6e9ece9144d4"
)


def load_embeddings():

    file_path = (
        EMBEDDINGS_DIR /
        f"{DOCUMENT_ID}_embeddings.json"
    )

    if not file_path.exists():

        raise FileNotFoundError(
            f"Embedding file not found:\n"
            f"{file_path}"
        )

    with open(
        file_path,
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


if __name__ == "__main__":

    print(
        "\n=============================="
    )

    print(
        " ResearchMind - Qdrant Index"
    )

    print(
        "==============================\n"
    )

    chunks = load_embeddings()

    print(
        f"Loaded {len(chunks)} embedded chunks."
    )

    db = QdrantDatabase()

    db.insert_chunks(
        chunks
    )

    print(
        "\nTotal vectors in Qdrant:",
        db.count()
    )

    db.client.close()