from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct
)
from pathlib import Path
import json
import uuid
import hashlib


class QdrantDatabase:

    COLLECTION_NAME = "researchmind_papers"

    VECTOR_SIZE = 1024

    def __init__(
        self,
        storage_path: str = "data/qdrant"
    ):

        Path(storage_path).mkdir(
            parents=True,
            exist_ok=True
        )

        self.client = QdrantClient(
            path=storage_path
        )

        self._create_collection()

    def _create_collection(self):

        collections = (
            self.client.get_collections()
        )

        existing = [
            collection.name
            for collection in collections.collections
        ]

        if self.COLLECTION_NAME not in existing:

            self.client.create_collection(

                collection_name=self.COLLECTION_NAME,

                vectors_config=VectorParams(
                    size=self.VECTOR_SIZE,
                    distance=Distance.COSINE
                )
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

    def insert_chunks(
        self,
        embedded_chunks: list[dict]
    ):

        points = []

        for chunk in embedded_chunks:
            # Create a deterministic UUID from document ID + chunk number
            unique_key = (
                f"{chunk['document_id']}:"
                f"{chunk['chunk_number']}"
            )

            point_id = str(
                uuid.uuid5(
                    uuid.NAMESPACE_URL,
                    unique_key
                )
            )

            payload = {

                "document_id":
                    chunk["document_id"],

                "chunk_id":
                    chunk["chunk_id"],

                "filename":
                    chunk["filename"],

                "title":
                    chunk["title"],

                "doi":
                    chunk["doi"],

                "publication_year":
                    chunk["publication_year"],

                "section":
                    chunk["section"],

                "section_level":
                    chunk["section_level"],

                "chunk_number":
                    chunk["chunk_number"],

                "text":
                    chunk["text"]
            }

            points.append(
                PointStruct(

                    id=point_id,

                    vector=chunk[
                        "embedding"
                    ],

                    payload=payload
                )
            )

        self.client.upsert(

            collection_name=self.COLLECTION_NAME,

            points=points
        )

        print(
            f"Inserted {len(points)} chunks."
        )

    def search(
            self,
            query_vector: list[float],
            limit: int = 5
    ):

        results = self.client.query_points(

            collection_name=self.COLLECTION_NAME,

            query=query_vector,

            limit=limit,

            with_payload=True
        )

        return results.points

    def count(self):

        result = self.client.count(
            collection_name=self.COLLECTION_NAME,
            exact=True
        )

        return result.count

    def close(self):
        """
        Explicitly close the Qdrant client.
        """
        if self.client is not None:
            self.client.close()
            self.client = None