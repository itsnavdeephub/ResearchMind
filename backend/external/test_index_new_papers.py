from backend.ingestion.pipeline import (
    process_document
)

from backend.external.index_to_qdrant import (
    QdrantIndexer
)


PDF_PATH = (
    "data/external/pdfs/"
    "8c5dc4ca43ea1585.pdf"
)


if __name__ == "__main__":

    print("\n================================")
    print("     NEW PAPER → QDRANT")
    print("================================")

    # ---------------------------------
    # STEP 1
    # PDF → MinerU → chunks
    # ---------------------------------

    print(
        "\n[1/2] Processing PDF with MinerU..."
    )

    document = process_document(
        PDF_PATH
    )

    print(
        "\nDocument:",
        document["title"]
    )

    print(
        "Document ID:",
        document["document_id"]
    )

    print(
        "Chunks:",
        len(
            document["chunks"]
        )
    )

    # ---------------------------------
    # STEP 2
    # Chunks → BGE-M3 → Qdrant
    # ---------------------------------

    print(
        "\n[2/2] Indexing into Qdrant..."
    )

    indexer = QdrantIndexer()

    try:
        indexer.index_document(document)

    finally:
        indexer.close()

    print(
        "\n================================"
    )

    print(
        "       COMPLETE"
    )

    print(
        "================================"
    )

    print(
        "\nPaper successfully indexed."
    )

    print(
        "Qdrant vectors:",
        indexer.db.count()
    )