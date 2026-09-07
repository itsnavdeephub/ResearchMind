import json
from pathlib import Path

from backend.retrieval.embeddings import BGEEmbedder


PROCESSED_DIR = Path(
    "data/processed"
)


def load_document(
    document_id: str
) -> dict:

    document_path = (
        PROCESSED_DIR /
        f"{document_id}.json"
    )

    if not document_path.exists():

        raise FileNotFoundError(
            f"Document not found:\n"
            f"{document_path}"
        )

    with open(
        document_path,
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


def create_embeddings(
    document_id: str
) -> list[dict]:

    # -----------------------------
    # Load document
    # -----------------------------

    document = load_document(
        document_id
    )

    chunks = document.get(
        "chunks",
        []
    )

    if not chunks:

        raise ValueError(
            "No chunks found in document."
        )

    print(
        f"Found {len(chunks)} chunks."
    )

    # -----------------------------
    # Extract text
    # -----------------------------

    valid_chunks = []

    for chunk in chunks:

        text = chunk.get(
            "text",
            ""
        ).strip()

        if text:

            valid_chunks.append(
                chunk
            )

    if not valid_chunks:

        raise ValueError(
            "No valid chunk text found."
        )

    print(
        f"Valid chunks: "
        f"{len(valid_chunks)}"
    )

    # -----------------------------
    # Prepare texts
    # -----------------------------

    texts = [
        chunk["text"].strip()
        for chunk in valid_chunks
    ]

    # -----------------------------
    # Load BGE-M3
    # -----------------------------

    print(
        "\nLoading BGE-M3..."
    )

    embedder = BGEEmbedder()

    # -----------------------------
    # Generate embeddings
    # -----------------------------

    print(
        "\nGenerating embeddings..."
    )

    embeddings = (
        embedder.encode_documents(
            texts
        )
    )

    # -----------------------------
    # Create embedded chunks
    # -----------------------------

    embedded_chunks = []

    for index, (
        chunk,
        embedding
    ) in enumerate(
        zip(
            valid_chunks,
            embeddings
        )
    ):

        # IMPORTANT:
        # Use the actual list index
        # instead of chunk["chunk_number"]

        chunk_number = index

        chunk_id = (
            f"{document_id}_"
            f"chunk_{chunk_number}"
        )

        embedded_chunk = {

            "document_id":
                document[
                    "document_id"
                ],

            "filename":
                document.get(
                    "filename"
                ),

            "title":
                document.get(
                    "title"
                ),

            "doi":
                document.get(
                    "doi"
                ),

            "publication_year":
                document.get(
                    "publication_year"
                ),

            "chunk_id":
                chunk_id,

            "section":
                chunk.get(
                    "section"
                ),

            "section_level":
                chunk.get(
                    "section_level"
                ),

            "chunk_number":
                chunk_number,

            "text":
                chunk["text"].strip(),

            "embedding":
                embedding
        }

        embedded_chunks.append(
            embedded_chunk
        )

    return embedded_chunks


def save_embeddings(
    document_id: str,
    embedded_chunks: list[dict]
):

    output_dir = Path(
        "data/embeddings"
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = (
        output_dir /
        f"{document_id}_embeddings.json"
    )

    with open(
        output_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            embedded_chunks,
            file,
            ensure_ascii=False,
            indent=2
        )

    return output_file


if __name__ == "__main__":

    DOCUMENT_ID = (
        "b9740e63-392c-490a-9498-6e9ece9144d4"
    )

    print(
        "\n================================"
    )

    print(
        "   ResearchMind - BGE-M3"
    )

    print(
        "================================\n"
    )

    embedded_chunks = (
        create_embeddings(
            DOCUMENT_ID
        )
    )

    print(
        "\n========== RESULT =========="
    )

    print(
        "Chunks embedded:",
        len(embedded_chunks)
    )

    if embedded_chunks:

        print(
            "Embedding dimension:",
            len(
                embedded_chunks[0][
                    "embedding"
                ]
            )
        )

        print(
            "First chunk ID:",
            embedded_chunks[0][
                "chunk_id"
            ]
        )

        print(
            "Last chunk ID:",
            embedded_chunks[-1][
                "chunk_id"]
            )

    output_file = save_embeddings(
        DOCUMENT_ID,
        embedded_chunks
    )

    print(
        "\nEmbeddings saved to:"
    )

    print(
        output_file
    )

    print(
        "\nStep 5 embedding complete."
    )