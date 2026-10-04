from backend.retrieval.embeddings import BGEEmbedder
from backend.database.qdrant_db import QdrantDatabase


class QdrantIndexer:

    def __init__(self):
        print("\nLoading BGE-M3...")
        self.embedder = BGEEmbedder()

        print("Connecting to Qdrant...")
        self.db = QdrantDatabase()

    def index_document(self, document: dict) -> int:
        """
        Embed all canonical document chunks and insert them into Qdrant.

        The document must already contain:
            - document_id
            - chunks
            - each chunk must contain:
                - chunk_id
                - chunk_number
                - text
        """

        # --------------------------------------------------
        # Validate document
        # --------------------------------------------------

        document_id = document.get("document_id")

        if not document_id:
            raise ValueError(
                "Document is missing required 'document_id'."
            )

        chunks = document.get("chunks", [])

        if not chunks:
            raise ValueError(
                "Document contains no chunks."
            )

        # --------------------------------------------------
        # Validate chunk identity
        # --------------------------------------------------

        chunk_ids = []
        chunk_numbers = []

        for index, chunk in enumerate(chunks):

            if not isinstance(chunk, dict):
                raise ValueError(
                    f"Chunk at index {index} is not a dictionary."
                )

            chunk_id = chunk.get("chunk_id")

            if not chunk_id:
                raise ValueError(
                    f"Chunk at index {index} is missing 'chunk_id'. "
                    "Chunk IDs must be created by the ingestion pipeline."
                )

            chunk_number = chunk.get("chunk_number")

            if chunk_number is None:
                raise ValueError(
                    f"Chunk '{chunk_id}' is missing 'chunk_number'."
                )

            text = chunk.get("text")

            if not text or not isinstance(text, str):
                raise ValueError(
                    f"Chunk '{chunk_id}' contains invalid or empty text."
                )

            chunk_ids.append(chunk_id)
            chunk_numbers.append(chunk_number)

        # --------------------------------------------------
        # Detect duplicate chunk IDs
        # --------------------------------------------------

        if len(chunk_ids) != len(set(chunk_ids)):
            raise ValueError(
                "Duplicate chunk_id values detected. "
                "Every chunk must have a unique chunk_id."
            )

        # --------------------------------------------------
        # Detect duplicate chunk numbers
        # --------------------------------------------------

        if len(chunk_numbers) != len(set(chunk_numbers)):
            raise ValueError(
                "Duplicate chunk_number values detected. "
                "Chunk numbering must be globally unique within "
                "the document."
            )

        # --------------------------------------------------
        # Validate canonical chunk IDs
        # --------------------------------------------------

        for chunk in chunks:

            expected_chunk_id = (
                f"{document_id}_chunk_{chunk['chunk_number']}"
            )

            if chunk["chunk_id"] != expected_chunk_id:
                raise ValueError(
                    f"Invalid chunk_id '{chunk['chunk_id']}'. "
                    f"Expected '{expected_chunk_id}'."
                )

        # --------------------------------------------------
        # Extract chunk text
        # --------------------------------------------------

        texts = [
            chunk["text"]
            for chunk in chunks
        ]

        print(
            f"\nEmbedding {len(texts)} chunks with BGE-M3..."
        )

        # --------------------------------------------------
        # Generate BGE-M3 embeddings
        # --------------------------------------------------

        embeddings = self.embedder.encode_documents(texts)

        # --------------------------------------------------
        # Validate embedding count
        # --------------------------------------------------

        if len(embeddings) != len(chunks):
            raise RuntimeError(
                "Embedding count does not match chunk count. "
                f"Chunks: {len(chunks)}, "
                f"Embeddings: {len(embeddings)}"
            )

        print(
            f"Generated {len(embeddings)} embeddings."
        )

        # --------------------------------------------------
        # Prepare Qdrant records
        # --------------------------------------------------

        embedded_chunks = []

        for chunk, embedding in zip(chunks, embeddings):

            embedded_chunks.append({

                # -----------------------------
                # Stable document identity
                # -----------------------------

                "document_id": document_id,

                # -----------------------------
                # Stable chunk identity
                # -----------------------------

                "chunk_id": chunk["chunk_id"],

                "chunk_number": chunk["chunk_number"],

                # -----------------------------
                # Document metadata
                # -----------------------------

                "filename": document.get(
                    "filename",
                    ""
                ),

                "title": document.get(
                    "title",
                    ""
                ),

                "doi": document.get(
                    "doi"
                ),

                "openalex_id": document.get(
                    "openalex_id"
                ),

                "arxiv_id": document.get(
                    "arxiv_id"
                ),

                "publication_year": document.get(
                    "publication_year"
                ),

                # -----------------------------
                # Section metadata
                # -----------------------------

                "section": chunk.get(
                    "section",
                    ""
                ),

                "section_level": chunk.get(
                    "section_level",
                    0
                ),

                # -----------------------------
                # Original text
                # -----------------------------

                "text": chunk["text"],

                # -----------------------------
                # BGE-M3 vector
                # -----------------------------

                "embedding": embedding,
            })

        # --------------------------------------------------
        # Insert into Qdrant
        # --------------------------------------------------

        self.db.insert_chunks(
            embedded_chunks
        )

        # --------------------------------------------------
        # Final report
        # --------------------------------------------------

        total_vectors = self.db.count()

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
            "Document ID:",
            document_id
        )

        print(
            "Chunks inserted:",
            len(embedded_chunks)
        )

        print(
            "Total vectors:",
            total_vectors
        )

        return len(embedded_chunks)

    def close(self):
        """
        Close resources if the Qdrant implementation
        exposes an explicit close method.
        """

        if hasattr(self.db, "close"):
            self.db.close()