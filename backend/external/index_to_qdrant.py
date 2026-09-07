from backend.retrieval.embeddings import BGEEmbedder
from backend.database.qdrant_db import QdrantDatabase


class QdrantIndexer:

    def __init__(self):

        print("\nLoading BGE-M3...")

        self.embedder = BGEEmbedder()

        print("Connecting to Qdrant...")

        self.db = QdrantDatabase()

    def index_document(
        self,
        document: dict
    ):

        chunks = document.get(
            "chunks",
            []
        )

        if not chunks:

            raise ValueError(
                "Document contains no chunks."
            )

        print(
            f"\nEmbedding {len(chunks)} chunks..."
        )

        # -----------------------------
        # Extract chunk text
        # -----------------------------

        texts = [
            chunk["text"]
            for chunk in chunks
        ]

        # -----------------------------
        # BGE-M3 embeddings
        # -----------------------------

        embeddings = (
            self.embedder.encode_documents(
                texts
            )
        )

        print(
            f"Generated {len(embeddings)} embeddings."
        )

        # -----------------------------
        # Prepare Qdrant records
        # -----------------------------

        embedded_chunks = []

        for chunk, embedding in zip(
                chunks,
                embeddings
        ):
            chunk_number = chunk.get(
                "chunk_number",
                len(embedded_chunks)
            )

            chunk_id = chunk.get(
                "chunk_id",
                f"{document['document_id']}_chunk_{chunk_number}"
            )

            embedded_chunks.append({

                "document_id":
                    document["document_id"],

                "chunk_id":
                    chunk_id,

                "filename":
                    document.get(
                        "filename",
                        ""
                    ),

                "title":
                    document.get(
                        "title",
                        ""
                    ),

                "doi":
                    document.get(
                        "doi"
                    ),

                "publication_year":
                    document.get(
                        "year"
                    ),

                "section":
                    chunk.get(
                        "section",
                        ""
                    ),

                "section_level":
                    chunk.get(
                        "section_level",
                        0
                    ),

                "chunk_number":
                    chunk_number,

                "text":
                    chunk["text"],

                "embedding":
                    embedding
            })

        # -----------------------------
        # Insert into Qdrant
        # -----------------------------

        self.db.insert_chunks(
            embedded_chunks
        )

        print(
            "\n================================"
        )

        print(
            "       QDRANT INDEXING"
        )

        print(
            "================================"
        )

        print(
            "Chunks inserted:",
            len(embedded_chunks)
        )

        print(
            "Total vectors:",
            self.db.count()
        )

    def close(self):

        # Local Qdrant client will be
        # released when the object exits.
        pass