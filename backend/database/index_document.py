import json
import sys
from pathlib import Path

from backend.database.qdrant_db import QdrantDatabase


EMBEDDINGS_DIR = Path("data/embeddings")


def load_embeddings(file_path: Path):
    """Load one embedding JSON file."""

    if not file_path.exists():
        raise FileNotFoundError(
            f"Embedding file not found:\n{file_path}"
        )

    with open(file_path, "r", encoding="utf-8") as file:
        chunks = json.load(file)

    if not isinstance(chunks, list):
        raise ValueError(
            f"Embedding file must contain a list: {file_path}"
        )

    if not chunks:
        raise ValueError(
            f"Embedding file is empty: {file_path}"
        )

    return chunks


def index_embedding_file(
    db: QdrantDatabase,
    file_path: Path,
):
    """Load and index one embedding file."""

    chunks = load_embeddings(file_path)

    print(f"\nIndexing: {file_path.name}")
    print(f"Loaded {len(chunks)} embedded chunks.")

    db.insert_chunks(chunks)

    print(f"Qdrant count after indexing: {db.count()}")


def resolve_embedding_files(arguments):
    """
    Resolve embedding files from command-line arguments.

    With no arguments:
        index every *_embeddings.json file.

    With arguments:
        accept either an embedding JSON file or a processed JSON file.
    """

    if not arguments:
        files = sorted(
            EMBEDDINGS_DIR.glob("*_embeddings.json")
        )

        if not files:
            raise FileNotFoundError(
                f"No embedding files found in:\n{EMBEDDINGS_DIR}"
            )

        return files

    resolved = []

    for argument in arguments:
        path = Path(argument)

        if path.suffix.lower() != ".json":
            raise ValueError(
                f"Expected a JSON file:\n{path}"
            )

        if not path.exists():
            raise FileNotFoundError(
                f"JSON file not found:\n{path}"
            )

        # Direct embedding file.
        if path.name.endswith("_embeddings.json"):
            resolved.append(path)
            continue

        # Processed document JSON.
        # The corresponding embedding file is generated from its
        # document_id.
        with open(path, "r", encoding="utf-8") as file:
            document = json.load(file)

        if not isinstance(document, dict):
            raise ValueError(
                f"Processed document must contain an object:\n{path}"
            )

        document_id = document.get("document_id")

        if not document_id:
            raise ValueError(
                f"Processed document has no document_id:\n{path}"
            )

        embedding_file = (
            EMBEDDINGS_DIR
            / f"{document_id}_embeddings.json"
        )

        if not embedding_file.exists():
            raise FileNotFoundError(
                "Embedding file for the processed document was not found:\n"
                f"{embedding_file}\n\n"
                "Generate embeddings for this document before indexing it."
            )

        resolved.append(embedding_file)

    # Preserve order while removing duplicates.
    unique_files = []
    seen = set()

    for file_path in resolved:
        key = str(file_path.resolve())

        if key in seen:
            continue

        seen.add(key)
        unique_files.append(file_path)

    return unique_files


if __name__ == "__main__":

    print("\n==============================")
    print(" ResearchMind - Qdrant Index")
    print("==============================\n")

    embedding_files = resolve_embedding_files(
        sys.argv[1:]
    )

    db = QdrantDatabase()

    try:
        for file_path in embedding_files:
            index_embedding_file(
                db,
                file_path,
            )

        print("\n==============================")
        print(" Qdrant indexing completed")
        print("==============================")

        print(
            f"\nFinal Qdrant vector count: {db.count()}"
        )

    finally:
        try:
            db.close()
        except Exception:
            pass