import uuid
from pathlib import Path
import hashlib
import threading

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    FieldCondition,
    MatchAny,
)


class QdrantDatabase:

    COLLECTION_NAME = "researchmind_papers"

    VECTOR_SIZE = 1024

    _shared_clients: dict[str, QdrantClient] = {}
    _ref_counts: dict[str, int] = {}
    _lock = threading.Lock()

    def __init__(
        self,
        storage_path: str = "data/qdrant",
    ):
        self.storage_path = Path(storage_path)

        self.storage_path.mkdir(
            parents=True,
            exist_ok=True,
        )

        self._closed = False
        self._client: QdrantClient | None = None

        with QdrantDatabase._lock:
            abs_key = str(self.storage_path.resolve())
            QdrantDatabase._ref_counts[abs_key] = (
                QdrantDatabase._ref_counts.get(abs_key, 0) + 1
            )
            self._ensure_client_locked()

    @staticmethod
    def _is_client_closed(client) -> bool:
        """
        Check if a QdrantClient or its underlying local storage is closed.
        """
        if client is None:
            return True
        inner = getattr(client, "_client", None)
        if inner is None:
            return True
        return bool(
            getattr(inner, "closed", False)
            or getattr(inner, "_closed", False)
        )

    def _ensure_client_locked(self) -> QdrantClient:
        abs_key = str(self.storage_path.resolve())
        client = QdrantDatabase._shared_clients.get(abs_key)

        if client is not None and not self._is_client_closed(client):
            self._client = client
            self._closed = False
            return self._client

        # If previous client is closed or not present, clean it up
        if abs_key in QdrantDatabase._shared_clients:
            del QdrantDatabase._shared_clients[abs_key]

        try:
            client = QdrantClient(
                path=str(self.storage_path),
            )
            QdrantDatabase._shared_clients[abs_key] = client
            self._client = client
            self._closed = False
            self._create_collection()
        except Exception as exc:
            print(
                f"[QdrantDatabase] Notice on {self.storage_path} ({exc}). Using memory fallback."
            )
            client = QdrantClient(":memory:")
            QdrantDatabase._shared_clients[abs_key] = client
            self._client = client
            self._closed = False
            self._create_collection()

        return self._client

    def _ensure_client(self) -> QdrantClient:
        """
        Ensure an active, non-closed QdrantClient is available.
        """
        if self._client is not None and not self._is_client_closed(self._client):
            return self._client

        with QdrantDatabase._lock:
            return self._ensure_client_locked()

    @property
    def client(self) -> QdrantClient:
        return self._ensure_client()

    @client.setter
    def client(self, value):
        self._client = value

    def _create_collection(self):
        client = self._client or self.client
        collections = client.get_collections()

        existing = {
            collection.name
            for collection in collections.collections
        }

        if self.COLLECTION_NAME not in existing:

            client.create_collection(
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

        with QdrantDatabase._lock:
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
        document_ids: set[str] | list[str] | None = None,
    ):
        if len(query_vector) != self.VECTOR_SIZE:
            raise ValueError(
                f"Invalid query vector dimension: "
                f"{len(query_vector)} != "
                f"{self.VECTOR_SIZE}"
            )

        query_filter = None
        if document_ids:
            doc_list = [str(d) for d in document_ids if d]
            if doc_list:
                query_filter = Filter(
                    must=[
                        FieldCondition(
                            key="document_id",
                            match=MatchAny(any=doc_list),
                        )
                    ]
                )

        with QdrantDatabase._lock:
            results = self.client.query_points(
                collection_name=self.COLLECTION_NAME,
                query=query_vector,
                query_filter=query_filter,
                limit=limit,
                with_payload=True,
            )

        return results.points

    def count(self):
        with QdrantDatabase._lock:
            result = self.client.count(
                collection_name=self.COLLECTION_NAME,
                exact=True,
            )

        return result.count

    def close(self):
        """
        Release this instance's reference to the Qdrant client.
        When all references are released, close the underlying client.
        """
        with QdrantDatabase._lock:
            if self._closed:
                return
            self._closed = True

            abs_key = str(self.storage_path.resolve())
            current_ref = QdrantDatabase._ref_counts.get(abs_key, 0) - 1
            if current_ref <= 0:
                QdrantDatabase._ref_counts.pop(abs_key, None)
                client = QdrantDatabase._shared_clients.pop(abs_key, None)
                if client is not None:
                    try:
                        client.close()
                    except Exception:
                        pass
            else:
                QdrantDatabase._ref_counts[abs_key] = current_ref

            self._client = None