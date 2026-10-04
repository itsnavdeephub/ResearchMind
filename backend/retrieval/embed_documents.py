import json
from pathlib import Path

from backend.retrieval.embeddings import BGEEmbedder


class DocumentEmbedder:
    """
    Generate BGE-M3 embeddings for an already processed document.

    IMPORTANT:
    This class does NOT create or renumber chunk identities.

    Canonical chunk_id and chunk_number values must come from
    the ingestion pipeline.
    """

    def __init__(self):
        print("\nLoading BGE-M3...")
        self.embedder = BGEEmbedder()

    def embed_document(self, document: dict):
        """
        Generate embeddings for all chunks in a document.

        Returns a list containing the original chunk metadata
        plus the generated embedding.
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
        # Validate canonical chunk identity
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
                    f"Chunk at index {index} is missing "
                    "'chunk_id'."
                )

            chunk_number = chunk.get("chunk_number")

            if chunk_number is None:
                raise ValueError(
                    f"Chunk '{chunk_id}' is missing "
                    "'chunk_number'."
                )

            text = chunk.get("text")

            if not text or not isinstance(text, str):
                raise ValueError(
                    f"Chunk '{chunk_id}' contains empty "
                    "or invalid text."
                )

            chunk_ids.append(chunk_id)
            chunk_numbers.append(chunk_number)

        # --------------------------------------------------
        # Check duplicate IDs
        # --------------------------------------------------

        if len(chunk_ids) != len(set(chunk_ids)):
            raise ValueError(
                "Duplicate chunk_id values detected."
            )

        # --------------------------------------------------
        # Check duplicate numbers
        # --------------------------------------------------

        if len(chunk_numbers) != len(set(chunk_numbers)):
            raise ValueError(
                "Duplicate chunk_number values detected."
            )

        # --------------------------------------------------
        # Verify canonical chunk ID format
        # --------------------------------------------------

        for chunk in chunks:

            expected_chunk_id = (
                f"{document_id}_chunk_{chunk['chunk_number']}"
            )

            if chunk["chunk_id"] != expected_chunk_id:
                raise ValueError(
                    f"Invalid chunk_id "
                    f"'{chunk['chunk_id']}'. "
                    f"Expected '{expected_chunk_id}'."
                )

        # --------------------------------------------------
        # Extract text
        # --------------------------------------------------

        texts = [
            chunk["text"]
            for chunk in chunks
        ]

        print(
            f"\nEmbedding {len(texts)} chunks..."
        )

        # --------------------------------------------------
        # Generate BGE-M3 embeddings
        # --------------------------------------------------

        embeddings = self.embedder.encode_documents(
            texts
        )

        # --------------------------------------------------
        # Validate embedding count
        # --------------------------------------------------

        if len(embeddings) != len(chunks):
            raise RuntimeError(
                "Embedding count does not match chunk count. "
                f"Chunks: {len(chunks)}, "
                f"Embeddings: {len(embeddings)}"
            )

        # --------------------------------------------------
        # Build embedded chunks
        # --------------------------------------------------

        embedded_chunks = []

        for chunk, embedding in zip(
            chunks,
            embeddings
        ):

            # IMPORTANT:
            # We preserve the original chunk object.
            # We do NOT renumber it.

            embedded_chunk = dict(chunk)

            embedded_chunk["embedding"] = embedding

            # Explicitly preserve canonical identity.

            embedded_chunk["document_id"] = (
                document_id
            )

            embedded_chunk["chunk_id"] = (
                chunk["chunk_id"]
            )

            embedded_chunk["chunk_number"] = (
                chunk["chunk_number"]
            )

            embedded_chunks.append(
                embedded_chunk
            )

        print(
            f"Generated {len(embedded_chunks)} "
            "embedded chunks."
        )

        return embedded_chunks

    def save_embeddings(
        self,
        embedded_chunks,
        output_file
    ):
        """
        Save embedded chunks to JSON.

        The canonical chunk_id and chunk_number are
        preserved exactly as generated by ingestion.
        """

        if not embedded_chunks:
            raise ValueError(
                "No embedded chunks to save."
            )

        output_path = Path(output_file)

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        # --------------------------------------------------
        # Validate before writing
        # --------------------------------------------------

        for index, chunk in enumerate(
            embedded_chunks
        ):

            if not chunk.get("document_id"):
                raise ValueError(
                    f"Embedded chunk {index} is missing "
                    "'document_id'."
                )

            if not chunk.get("chunk_id"):
                raise ValueError(
                    f"Embedded chunk {index} is missing "
                    "'chunk_id'."
                )

            if chunk.get("chunk_number") is None:
                raise ValueError(
                    f"Embedded chunk {index} is missing "
                    "'chunk_number'."
                )

        # --------------------------------------------------
        # Write JSON
        # --------------------------------------------------

        with output_path.open(
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                embedded_chunks,
                file,
                ensure_ascii=False,
                indent=2
            )

        print(
            f"\nEmbeddings saved to:"
            f"\n{output_path}"
        )

    def embed_and_save(
        self,
        document: dict,
        output_file
    ):
        """
        Convenience method:
        document -> BGE-M3 -> JSON
        """

        embedded_chunks = self.embed_document(
            document
        )

        self.save_embeddings(
            embedded_chunks,
            output_file
        )

        return embedded_chunks