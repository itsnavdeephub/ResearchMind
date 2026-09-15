from collections import defaultdict

from backend.retrieval.bm25 import BM25Retriever
from backend.database.qdrant_db import QdrantDatabase
from backend.retrieval.embeddings import BGEEmbedder


class HybridRetriever:
    """
    Hybrid dense + sparse retriever.

    Retrieval pipeline:

        Query
          │
          ├── BGE-M3 → Qdrant
          │
          └── BM25
                 │
                 ▼
                RRF
                 │
                 ▼
          Hybrid results

    RRF combines rank positions rather than raw retrieval scores.
    """

    def __init__(
        self,
        dense_top_k: int = 20,
        bm25_top_k: int = 20,
        rrf_k: int = 60,
    ):
        self.dense_top_k = dense_top_k
        self.bm25_top_k = bm25_top_k
        self.rrf_k = rrf_k

        print("\nLoading BGE-M3...")
        self.embedder = BGEEmbedder()

        print("Connecting to Qdrant...")
        self.qdrant = QdrantDatabase()

        print("Loading BM25...")
        self.bm25 = BM25Retriever()

    # ==========================================================
    # DENSE RETRIEVAL
    # ==========================================================

    def dense_search(
        self,
        query: str,
        top_k: int = None,
    ):
        """
        Search Qdrant using a BGE-M3 query embedding.
        """

        if not query or not query.strip():
            return []

        if top_k is None:
            top_k = self.dense_top_k

        # --------------------------------------------------
        # Encode query
        # --------------------------------------------------

        query_vector = self.embedder.encode_query(
            query
        )

        # --------------------------------------------------
        # Search Qdrant
        # --------------------------------------------------

        results = self.qdrant.search(
            query_vector=query_vector,
            limit=top_k,
        )

        return results

    # ==========================================================
    # BM25 RETRIEVAL
    # ==========================================================

    def sparse_search(
        self,
        query: str,
        top_k: int = None,
    ):
        """
        Search the complete BM25 corpus.
        """

        if not query or not query.strip():
            return []

        if top_k is None:
            top_k = self.bm25_top_k

        return self.bm25.search(
            query=query,
            top_k=top_k,
        )

    # ==========================================================
    # RRF
    # ==========================================================

    def reciprocal_rank_fusion(
        self,
        dense_results,
        sparse_results,
        top_k: int = 10,
    ):
        """
        Combine dense and BM25 rankings using
        Reciprocal Rank Fusion.

        RRF score:

            RRF(d) = Σ 1 / (k + rank)

        where k is the RRF constant.

        IMPORTANT:
        Raw BGE and BM25 scores are NOT combined.
        Only rank positions are used.
        """

        scores = defaultdict(float)
        documents = {}

        # --------------------------------------------------
        # Dense ranking
        # --------------------------------------------------

        for rank, result in enumerate(
            dense_results,
            start=1
        ):

            chunk_id = self._get_chunk_id(
                result
            )

            if not chunk_id:
                continue

            scores[chunk_id] += (
                1.0 /
                (self.rrf_k + rank)
            )

            documents[chunk_id] = result

        # --------------------------------------------------
        # BM25 ranking
        # --------------------------------------------------

        for rank, result in enumerate(
            sparse_results,
            start=1
        ):

            chunk_id = self._get_chunk_id(
                result
            )

            if not chunk_id:
                continue

            scores[chunk_id] += (
                1.0 /
                (self.rrf_k + rank)
            )

            # Prefer the existing dense result if
            # the chunk appeared in both systems.
            if chunk_id not in documents:
                documents[chunk_id] = result

        # --------------------------------------------------
        # Sort by RRF score
        # --------------------------------------------------

        ranked_chunk_ids = sorted(
            scores.keys(),
            key=lambda chunk_id: scores[
                chunk_id
            ],
            reverse=True,
        )

        # --------------------------------------------------
        # Build final results
        # --------------------------------------------------

        final_results = []

        for chunk_id in ranked_chunk_ids[:top_k]:

            result = dict(
                documents[chunk_id]
            )

            result["chunk_id"] = chunk_id

            result["rrf_score"] = float(
                scores[chunk_id]
            )

            final_results.append(
                result
            )

        return final_results

    # ==========================================================
    # COMPLETE HYBRID SEARCH
    # ==========================================================

    def search(
        self,
        query: str,
        top_k: int = 10,
    ):
        """
        Execute:

            BGE-M3
              +
            BM25
              ↓
            RRF

        Returns hybrid-ranked chunks.
        """

        if not query or not query.strip():
            return []

        print(
            f"\nHybrid search: {query}"
        )

        # --------------------------------------------------
        # Dense
        # --------------------------------------------------

        dense_results = self.dense_search(
            query=query,
            top_k=self.dense_top_k,
        )

        print(
            "Dense results:",
            len(dense_results)
        )

        # --------------------------------------------------
        # BM25
        # --------------------------------------------------

        sparse_results = self.sparse_search(
            query=query,
            top_k=self.bm25_top_k,
        )

        print(
            "BM25 results:",
            len(sparse_results)
        )

        # --------------------------------------------------
        # RRF
        # --------------------------------------------------

        hybrid_results = (
            self.reciprocal_rank_fusion(
                dense_results=dense_results,
                sparse_results=sparse_results,
                top_k=top_k,
            )
        )

        print(
            "RRF results:",
            len(hybrid_results)
        )

        return hybrid_results

    # ==========================================================
    # HELPERS
    # ==========================================================

    @staticmethod
    def _get_chunk_id(result):
        """
        Extract the canonical chunk_id from different
        result formats.
        """

        if not isinstance(result, dict):
            return None

        # Normal dictionary result.
        chunk_id = result.get(
            "chunk_id"
        )

        if chunk_id:
            return chunk_id

        # Some Qdrant wrappers may expose payload.
        payload = result.get(
            "payload"
        )

        if isinstance(payload, dict):
            return payload.get(
                "chunk_id"
            )

        return None

    # ==========================================================
    # CLOSE
    # ==========================================================

    def close(self):
        """
        Explicitly release Qdrant resources.
        """

        if hasattr(
            self.qdrant,
            "close"
        ):
            self.qdrant.close()