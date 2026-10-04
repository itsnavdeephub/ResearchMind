import uuid
from pathlib import Path
import hashlib

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
)


class QdrantDatabase:

    COLLECTION_NAME = "researchmind_papers"

    VECTOR_SIZE = 1024

    def __init__(
        self,
        storage_path: str = "data/qdrant",
    ):
        self.storage_path = Path(storage_path)

        self.storage_path.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.client = QdrantClient(
            path=str(self.storage_path),
        )

        self._create_collection()

    def _create_collection(self):
        collections = self.client.get_collections()

        existing = {
            collection.name
            for collection in collections.collections
        }

        if self.COLLECTION_NAME not in existing:

            self.client.create_collection(
                collection_name=self.COLLECTION_NAME,
                vectors_config=VectorParams(
                    size=self.VECTOR_SIZE,
                    distance=Distance.COSINE,
                ),
            )

            print(
                f"Created collection: "
                f"{self.COLLECTION_NAME}"
            )

        else:

            print(
                f"Collection already exists: "
                f"{self.COLLECTION_NAME}"
            )

    @staticmethod
    def _point_id(chunk_id: str) -> str:
        """
        Generate a deterministic UUID from a canonical chunk ID.
        """
        if not chunk_id:
            raise ValueError("chunk_id cannot be empty.")

        digest = hashlib.sha256(
            chunk_id.encode("utf-8")
        ).hexdigest()

        return str(uuid.UUID(hex=digest[:32]))

    def insert_chunks(
        self,
        embedded_chunks: list[dict],
    ):
        if not embedded_chunks:
            raise ValueError(
                "No embedded chunks supplied."
            )

        points = []

        seen_chunk_ids = set()

        for chunk in embedded_chunks:

            required_fields = [
                "document_id",
                "chunk_id",
                "chunk_number",
                "text",
                "embedding",
            ]

            missing = [
                field
                for field in required_fields
                if field not in chunk
            ]

            if missing:
                raise ValueError(
                    f"Chunk is missing fields: {missing}"
                )

            chunk_id = chunk["chunk_id"]

            if chunk_id in seen_chunk_ids:
                raise ValueError(
                    f"Duplicate chunk_id in input: "
                    f"{chunk_id}"
                )

            seen_chunk_ids.add(chunk_id)

            expected_chunk_id = (
                f"{chunk['document_id']}"
                f"_chunk_{chunk['chunk_number']}"
            )

            if chunk_id != expected_chunk_id:
                raise ValueError(
                    "Non-canonical chunk ID.\n"
                    f"Expected: {expected_chunk_id}\n"
                    f"Received: {chunk_id}"
                )

            embedding = chunk["embedding"]

            if len(embedding) != self.VECTOR_SIZE:
                raise ValueError(
                    f"Invalid embedding dimension for "
                    f"{chunk_id}: "
                    f"{len(embedding)} != "
                    f"{self.VECTOR_SIZE}"
                )

            point_id = self._point_id(
                chunk_id
            )

            payload = {
                "document_id": chunk["document_id"],
                "chunk_id": chunk["chunk_id"],
                "filename": chunk.get("filename"),
                "title": chunk.get("title"),
                "doi": chunk.get("doi"),
                "publication_year": chunk.get("publication_year"),
                "section": chunk.get("section"),
                "section_level": chunk.get("section_level"),
                "chunk_number": chunk["chunk_number"],
                "text": chunk["text"],
                "source": chunk.get("source"),
                "source_url": chunk.get("source_url"),
                "openalex_id": chunk.get("openalex_id"),
                "arxiv_id": chunk.get("arxiv_id"),
                "paper_url": chunk.get("paper_url"),
                "pdf_url": chunk.get("pdf_url"),
            }

            points.append(
                PointStruct(
                    id=point_id,
                    vector=embedding,
                    payload=payload,
                )
            )

        self.client.upsert(
            collection_name=self.COLLECTION_NAME,
            points=points,
        )

        print(
            f"Inserted {len(points)} chunks."
        )

    def search(
        self,
        query_vector: list[float],
        limit: int = 5,
    ):
        if len(query_vector) != self.VECTOR_SIZE:
            raise ValueError(
                f"Invalid query vector dimension: "
                f"{len(query_vector)} != "
                f"{self.VECTOR_SIZE}"
            )

        results = self.client.query_points(
            collection_name=self.COLLECTION_NAME,
            query=query_vector,
            limit=limit,
            with_payload=True,
        )

        return results.points

    def count(self):
        result = self.client.count(
            collection_name=self.COLLECTION_NAME,
            exact=True,
        )

        return result.count

    def close(self):
        if self.client is not None:
            self.client.close()
            self.client = None