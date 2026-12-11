
from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List, Optional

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

    RRF formula:

        RRF(d) = Σ 1 / (k + rank)

    Canonical chunk_id is used as the identity across:
        - Qdrant
        - BM25
        - RRF
    """

    def __init__(
        self,
        dense_top_k: int = 20,
        bm25_top_k: int = 20,
        rrf_k: int = 60,
        embedder: Optional[BGEEmbedder] = None,
    ):
        if dense_top_k <= 0:
            raise ValueError(
                "dense_top_k must be greater than 0."
            )

        if bm25_top_k <= 0:
            raise ValueError(
                "bm25_top_k must be greater than 0."
            )

        if rrf_k <= 0:
            raise ValueError(
                "rrf_k must be greater than 0."
            )

        self.dense_top_k = dense_top_k
        self.bm25_top_k = bm25_top_k
        self.rrf_k = rrf_k

        if embedder is not None:
            self.embedder = embedder
        else:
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
        top_k: Optional[int] = None,
        document_ids: Optional[set[str] | list[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search Qdrant using a BGE-M3 query embedding.

        Qdrant ScoredPoint objects are normalized into dictionaries
        before being returned.
        """

        if not query or not query.strip():
            return []

        if top_k is None:
            top_k = self.dense_top_k

        if top_k <= 0:
            return []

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
            document_ids=document_ids,
        )

        normalized_results = []
        seen_chunk_ids = set()

        for result in results:

            normalized_result = self._normalize_result(
                result
            )

            if normalized_result is None:
                continue

            chunk_id = self._get_chunk_id(
                normalized_result
            )

            if not chunk_id:
                continue

            if chunk_id in seen_chunk_ids:
                continue

            seen_chunk_ids.add(chunk_id)

            normalized_results.append(
                normalized_result
            )

        return normalized_results

    # ==========================================================
    # BM25 RETRIEVAL
    # ==========================================================

    def sparse_search(
        self,
        query: str,
        top_k: Optional[int] = None,
        document_ids: Optional[set[str] | list[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search the complete BM25 corpus.

        BM25 results are normalized into the same dictionary
        representation used by dense retrieval.
        """

        if not query or not query.strip():
            return []

        if top_k is None:
            top_k = self.bm25_top_k

        if top_k <= 0:
            return []

        results = self.bm25.search(
            query=query,
            top_k=top_k,
            document_ids=document_ids,
        )

        normalized_results = []
        seen_chunk_ids = set()

        for result in results:

            normalized_result = self._normalize_result(
                result
            )

            if normalized_result is None:
                continue

            chunk_id = self._get_chunk_id(
                normalized_result
            )

            if not chunk_id:
                continue

            if chunk_id in seen_chunk_ids:
                continue

            seen_chunk_ids.add(chunk_id)

            normalized_results.append(
                normalized_result
            )

        return normalized_results

    # ==========================================================
    # RRF
    # ==========================================================

    def reciprocal_rank_fusion(
        self,
        dense_results: List[Dict[str, Any]],
        sparse_results: List[Dict[str, Any]],
        top_k: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Combine dense and BM25 rankings using
        Reciprocal Rank Fusion.

        RRF:

            RRF(d) =
                1 / (k + dense_rank)
                +
                1 / (k + sparse_rank)

        Raw BGE and BM25 scores are NOT combined.

        Only rank positions are used.
        """

        if top_k <= 0:
            return []

        scores = defaultdict(float)
        documents: Dict[str, Dict[str, Any]] = {}

        dense_ranks: Dict[str, int] = {}
        sparse_ranks: Dict[str, int] = {}

        # --------------------------------------------------
        # Dense ranking
        # --------------------------------------------------

        for rank, result in enumerate(
            dense_results,
            start=1,
        ):

            normalized_result = self._normalize_result(
                result
            )

            if normalized_result is None:
                continue

            chunk_id = self._get_chunk_id(
                normalized_result
            )

            if not chunk_id:
                continue

            # Avoid duplicate ranks for the same chunk.
            if chunk_id in dense_ranks:
                continue

            dense_ranks[chunk_id] = rank

            scores[chunk_id] += (
                1.0
                / (
                    self.rrf_k
                    + rank
                )
            )

            # IMPORTANT:
            # Store normalized result, not raw Qdrant object.
            documents[chunk_id] = normalized_result

        # --------------------------------------------------
        # BM25 ranking
        # --------------------------------------------------

        for rank, result in enumerate(
            sparse_results,
            start=1,
        ):

            normalized_result = self._normalize_result(
                result
            )

            if normalized_result is None:
                continue

            chunk_id = self._get_chunk_id(
                normalized_result
            )

            if not chunk_id:
                continue

            # Avoid duplicate ranks for the same chunk.
            if chunk_id in sparse_ranks:
                continue

            sparse_ranks[chunk_id] = rank

            scores[chunk_id] += (
                1.0
                / (
                    self.rrf_k
                    + rank
                )
            )

            # If the chunk did not come from dense retrieval,
            # use its normalized BM25 result.
            #
            # If it exists already, keep the dense result so
            # that dense metadata and dense_score are preserved.
            if chunk_id not in documents:
                documents[chunk_id] = normalized_result

            # If the document came from both systems, preserve
            # BM25 score as additional metadata.
            else:
                existing = documents[chunk_id]

                if "bm25_score" in normalized_result:
                    existing["bm25_score"] = (
                        normalized_result["bm25_score"]
                    )

        # --------------------------------------------------
        # Sort by RRF score
        # --------------------------------------------------

        ranked_chunk_ids = sorted(
            scores.keys(),
            key=lambda chunk_id: (
                -scores[chunk_id],
                chunk_id,
            ),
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

            # Rank information.
            result["dense_rank"] = (
                dense_ranks.get(chunk_id)
            )

            result["bm25_rank"] = (
                sparse_ranks.get(chunk_id)
            )

            # Retrieval-source information.
            result["dense_retrieved"] = (
                chunk_id in dense_ranks
            )

            result["bm25_retrieved"] = (
                chunk_id in sparse_ranks
            )

            result["retrieved_by_both"] = (
                chunk_id in dense_ranks
                and chunk_id in sparse_ranks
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
        document_ids: Optional[set[str] | list[str]] = None,
    ) -> List[Dict[str, Any]]:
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

        if top_k <= 0:
            return []

        print(
            f"\nHybrid search: {query}"
        )

        # --------------------------------------------------
        # Dense
        # --------------------------------------------------

        dense_results = self.dense_search(
            query=query,
            top_k=max(self.dense_top_k, top_k),
            document_ids=document_ids,
        )

        print(
            "Dense results:",
            len(dense_results),
        )

        # --------------------------------------------------
        # BM25
        # --------------------------------------------------

        sparse_results = self.sparse_search(
            query=query,
            top_k=max(self.bm25_top_k, top_k),
            document_ids=document_ids,
        )

        print(
            "BM25 results:",
            len(sparse_results),
        )

        # --------------------------------------------------
        # Check overlap
        # --------------------------------------------------

        dense_ids = {
            self._get_chunk_id(result)
            for result in dense_results
            if self._get_chunk_id(result)
        }

        sparse_ids = {
            self._get_chunk_id(result)
            for result in sparse_results
            if self._get_chunk_id(result)
        }

        overlap = dense_ids & sparse_ids

        print(
            "Dense/BM25 overlap:",
            len(overlap),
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
            len(hybrid_results),
        )

        return hybrid_results

    # ==========================================================
    # HELPERS
    # ==========================================================

    @staticmethod
    def _get_chunk_id(
        result: Any,
    ) -> Optional[str]:
        """
        Extract canonical chunk_id from supported result formats.

        Supported:
            - normal dictionaries
            - dictionaries containing payload
            - Qdrant ScoredPoint
        """

        if result is None:
            return None

        # --------------------------------------------------
        # Dictionary
        # --------------------------------------------------

        if isinstance(result, dict):

            chunk_id = result.get(
                "chunk_id"
            )

            if chunk_id:
                return str(chunk_id)

            payload = result.get(
                "payload"
            )

            if isinstance(payload, dict):

                chunk_id = payload.get(
                    "chunk_id"
                )

                if chunk_id:
                    return str(chunk_id)

            return None

        # --------------------------------------------------
        # Qdrant ScoredPoint
        # --------------------------------------------------

        payload = getattr(
            result,
            "payload",
            None,
        )

        if isinstance(payload, dict):

            chunk_id = payload.get(
                "chunk_id"
            )

            if chunk_id:
                return str(chunk_id)

        chunk_id = getattr(
            result,
            "chunk_id",
            None,
        )

        if chunk_id:
            return str(chunk_id)

        return None

    # ----------------------------------------------------------
    # NORMALIZE RESULT
    # ----------------------------------------------------------

    @staticmethod
    def _normalize_result(
        result: Any,
    ) -> Optional[Dict[str, Any]]:
        """
        Convert dense Qdrant results and sparse BM25 results
        into one common dictionary representation.

        Required canonical fields:

            document_id
            chunk_id
            chunk_number
            text

        Dense result additionally preserves:

            dense_score
            qdrant_point_id

        BM25 result preserves:

            bm25_score
        """

        if result is None:
            return None

        # --------------------------------------------------
        # Already a dictionary
        # --------------------------------------------------

        if isinstance(result, dict):

            normalized = dict(
                result
            )
            if isinstance(normalized.get("chunk"), dict):
               chunk = dict(normalized["chunk"])

               if "score" in normalized:
                   chunk["bm25_score"] = float(
                        normalized["score"]
                   )

               normalized = chunk

            payload = normalized.get(
                "payload"
            )

            if isinstance(payload, dict):

                for key, value in payload.items():

                    if key not in normalized:
                        normalized[key] = value

            # If the dictionary already contains a score
            # under "score", preserve it as dense_score only
            # when dense_score does not already exist.
            if (
                "score" in normalized
                and "dense_score" not in normalized
            ):

                try:
                    normalized["dense_score"] = float(
                        normalized["score"]
                    )
                except (
                    TypeError,
                    ValueError,
                ):
                    pass

            return HybridRetriever._validate_normalized_result(
                normalized
            )

        # --------------------------------------------------
        # Qdrant ScoredPoint
        # --------------------------------------------------

        payload = getattr(
            result,
            "payload",
            None,
        )

        if not isinstance(payload, dict):
            return None

        normalized = dict(
            payload
        )

        # Preserve dense similarity score.
        score = getattr(
            result,
            "score",
            None,
        )

        if score is not None:

            try:
                normalized["dense_score"] = float(
                    score
                )
            except (
                TypeError,
                ValueError,
            ):
                pass

        # Preserve Qdrant point ID.
        point_id = getattr(
            result,
            "id",
            None,
        )

        if point_id is not None:
            normalized[
                "qdrant_point_id"
            ] = str(point_id)

        return HybridRetriever._validate_normalized_result(
            normalized
        )

    # ----------------------------------------------------------
    # VALIDATE NORMALIZED RESULT
    # ----------------------------------------------------------

    @staticmethod
    def _validate_normalized_result(
        result: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """
        Validate canonical chunk identity and required metadata.
        """

        document_id = result.get(
            "document_id"
        )

        chunk_id = result.get(
            "chunk_id"
        )

        chunk_number = result.get(
            "chunk_number"
        )

        text = result.get(
            "text"
        )

        # Required identity fields.
        if not document_id:
            return None

        if not chunk_id:
            return None

        if chunk_number is None:
            return None

        # Required text.
        if (
            not isinstance(text, str)
            or not text.strip()
        ):
            return None

        # Validate canonical chunk ID.
        expected_chunk_id = (
            f"{document_id}_chunk_{chunk_number}"
        )

        if str(chunk_id) != expected_chunk_id:

            raise ValueError(
                "Canonical chunk ID mismatch.\n"
                f"Expected: {expected_chunk_id}\n"
                f"Received: {chunk_id}"
            )

        # Normalize types.
        result["document_id"] = str(
            document_id
        )

        result["chunk_id"] = str(
            chunk_id
        )

        try:
            result["chunk_number"] = int(
                chunk_number
            )
        except (
            TypeError,
            ValueError,
        ):

            raise ValueError(
                f"Invalid chunk_number for "
                f"{chunk_id}: {chunk_number}"
            )

        result["text"] = text

        return result

    # ==========================================================
    # CLOSE
    # ==========================================================

    def close(self):
        """
        Explicitly release Qdrant resources.
        """

        if hasattr(
            self.qdrant,
            "close",
        ):
            self.qdrant.close()

        if hasattr(
            self.bm25,
            "close",
        ):
            self.bm25.close()

