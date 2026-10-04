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

        # ---------------------------------
        # Extract chunk texts
        # ---------------------------------

        texts = [
            chunk["text"]
            for chunk in chunks
        ]

        # ---------------------------------
        # Generate BGE-M3 embeddings
        # ---------------------------------

        embeddings = (
            self.embedder.embed_documents(
                texts
            )
        )

        # ---------------------------------
        # Build Qdrant records
        # ---------------------------------

        embedded_chunks = []

        for chunk, embedding in zip(
            chunks,
            embeddings
        ):

            embedded_chunks.append({

                "document_id":
                    document["document_id"],

                "chunk_id":
                    chunk["chunk_id"],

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
                    chunk["chunk_number"],

                "text":
                    chunk["text"],

                "embedding":
                    embedding
            })

        # ---------------------------------
        # Insert into Qdrant
        # ---------------------------------

        self.db.insert_chunks(
            embedded_chunks
        )

        print(
            "\nQdrant indexing complete."
        )

        print(
            "Total vectors:",
            self.db.count()
        )

    def close(self):

        # Qdrant local client doesn't require
        # explicit closing for our pipeline.
        pass