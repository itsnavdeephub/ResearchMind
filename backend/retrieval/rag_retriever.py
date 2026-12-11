
from __future__ import annotations

from typing import Any, Dict, List, Optional

from backend.retrieval.hybrid_retriever import HybridRetriever
from backend.retrieval.reranker import BGEReranker


class ResearchRetriever:
    """
    Complete research retrieval pipeline.

    Pipeline:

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
         Hybrid candidates
                │
                ▼
          BGE Reranker
                │
                ▼
          Final results

    Retrieval is corpus-wide.

    Canonical chunk identity:

        document_id
              +
        chunk_number
              ↓
        chunk_id
    """

    def __init__(
        self,
        dense_top_k: int = 20,
        bm25_top_k: int = 20,
        rrf_k: int = 60,
        reranker_batch_size: int = 8,
        embedder: Optional[Any] = None,
    ):
        """
        Initialize the complete retrieval pipeline.

        Qdrant:
            Dense retrieval using BGE-M3 embeddings.

        BM25:
            Sparse keyword retrieval.

        RRF:
            Rank-based fusion of dense and sparse results.

        BGE reranker:
            Cross-encoder reranking of RRF candidates.
        """

        if dense_top_k <= 0:
            raise ValueError(
                "dense_top_k must be greater than zero."
            )

        if bm25_top_k <= 0:
            raise ValueError(
                "bm25_top_k must be greater than zero."
            )

        if rrf_k <= 0:
            raise ValueError(
                "rrf_k must be greater than zero."
            )

        if reranker_batch_size <= 0:
            raise ValueError(
                "reranker_batch_size must be greater than zero."
            )

        # --------------------------------------------------
        # Hybrid retrieval
        # --------------------------------------------------

        print(
            "\nInitializing hybrid retrieval..."
        )

        self.hybrid = HybridRetriever(
            dense_top_k=dense_top_k,
            bm25_top_k=bm25_top_k,
            rrf_k=rrf_k,
            embedder=embedder,
        )

        # --------------------------------------------------
        # BGE reranker
        # --------------------------------------------------

        print(
            "\nInitializing reranker..."
        )

        self.reranker = BGEReranker(
            batch_size=reranker_batch_size
        )

        self._closed = False

    # ==========================================================
    # SEARCH
    # ==========================================================

    def refresh_corpus(self) -> bool:
        """Refresh BM25 corpus only if embedding files changed on disk."""
        if hasattr(self.hybrid, "bm25") and hasattr(self.hybrid.bm25, "refresh_if_needed"):
            return self.hybrid.bm25.refresh_if_needed()
        return False

    def search(
        self,
        query: str,
        candidate_k: int = 20,
        final_k: int = 5,
        document_ids: Optional[set[str] | list[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Execute the complete retrieval pipeline:

            Query
              ↓
        BGE-M3 + Qdrant
              +
            BM25
              ↓
            RRF
              ↓
        BGE Reranker
              ↓
          final results

        Args:
            query:
                Research question or search query.

            candidate_k:
                Number of RRF candidates passed to the reranker.

            final_k:
                Number of final reranked chunks returned.

        Returns:
            List of final reranked chunk dictionaries.
        """

        if self._closed:
            raise RuntimeError(
                "ResearchRetriever is closed."
            )

        if not query or not query.strip():
            return []

        if candidate_k <= 0:
            raise ValueError(
                "candidate_k must be greater than zero."
            )

        if final_k <= 0:
            raise ValueError(
                "final_k must be greater than zero."
            )

        if final_k > candidate_k:
            raise ValueError(
                "final_k cannot be greater than candidate_k."
            )

        # --------------------------------------------------
        # Dense + sparse + RRF
        # --------------------------------------------------

        candidates = self.hybrid.search(
            query=query,
            top_k=candidate_k,
            document_ids=document_ids,
        )

        print(
            f"\nHybrid candidates: {len(candidates)}"
        )

        if not candidates:
            return []

        # --------------------------------------------------
        # Validate hybrid candidates
        # --------------------------------------------------

        self._validate_candidates(
            candidates
        )

        # --------------------------------------------------
        # BGE reranking
        # --------------------------------------------------

        results = self.reranker.rerank(
            query=query,
            candidates=candidates,
            top_k=final_k,
        )

        print(
            f"Final reranked results: {len(results)}"
        )

        # --------------------------------------------------
        # Validate final results
        # --------------------------------------------------

        self._validate_results(
            results
        )

        return results

    # ==========================================================
    # VALIDATE HYBRID CANDIDATES
    # ==========================================================

    @staticmethod
    def _validate_candidates(
        candidates: List[Dict[str, Any]],
    ) -> None:
        """
        Validate that hybrid results preserve the canonical
        ResearchMind chunk identity and required metadata.
        """

        seen_chunk_ids = set()

        for index, candidate in enumerate(
            candidates
        ):

            if not isinstance(candidate, dict):
                raise ValueError(
                    f"Hybrid candidate {index} is not a dictionary."
                )

            document_id = candidate.get(
                "document_id"
            )

            chunk_id = candidate.get(
                "chunk_id"
            )

            chunk_number = candidate.get(
                "chunk_number"
            )

            text = candidate.get(
                "text"
            )

            if not document_id:
                raise ValueError(
                    f"Hybrid candidate {index} "
                    "is missing document_id."
                )

            if not chunk_id:
                raise ValueError(
                    f"Hybrid candidate {index} "
                    "is missing chunk_id."
                )

            if chunk_number is None:
                raise ValueError(
                    f"Hybrid candidate {index} "
                    "is missing chunk_number."
                )

            if not isinstance(text, str) or not text.strip():
                raise ValueError(
                    f"Hybrid candidate {index} "
                    "is missing valid text."
                )

            expected_chunk_id = (
                f"{document_id}_chunk_{chunk_number}"
            )

            if chunk_id != expected_chunk_id:
                raise ValueError(
                    "Canonical chunk ID mismatch.\n"
                    f"Expected: {expected_chunk_id}\n"
                    f"Received: {chunk_id}"
                )

            if chunk_id in seen_chunk_ids:
                raise ValueError(
                    f"Duplicate chunk_id in hybrid results: "
                    f"{chunk_id}"
                )

            seen_chunk_ids.add(
                chunk_id
            )

    # ==========================================================
    # VALIDATE FINAL RESULTS
    # ==========================================================

    @staticmethod
    def _validate_results(
        results: List[Dict[str, Any]],
    ) -> None:
        """
        Validate the final reranked results.

        The reranker must preserve:

            document_id
            chunk_id
            chunk_number
            text
            rrf_score

        and add:

            reranker_score
        """

        seen_chunk_ids = set()

        for index, result in enumerate(
            results
        ):

            if not isinstance(result, dict):
                raise ValueError(
                    f"Final result {index} "
                    "is not a dictionary."
                )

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

            if not document_id:
                raise ValueError(
                    f"Final result {index} "
                    "is missing document_id."
                )

            if not chunk_id:
                raise ValueError(
                    f"Final result {index} "
                    "is missing chunk_id."
                )

            if chunk_number is None:
                raise ValueError(
                    f"Final result {index} "
                    "is missing chunk_number."
                )

            if not isinstance(text, str) or not text.strip():
                raise ValueError(
                    f"Final result {index} "
                    "is missing valid text."
                )

            expected_chunk_id = (
                f"{document_id}_chunk_{chunk_number}"
            )

            if chunk_id != expected_chunk_id:
                raise ValueError(
                    "Canonical chunk ID mismatch "
                    "after reranking.\n"
                    f"Expected: {expected_chunk_id}\n"
                    f"Received: {chunk_id}"
                )

            if "rrf_score" not in result:
                raise ValueError(
                    f"Final result {index} "
                    "is missing rrf_score."
                )

            if "reranker_score" not in result:
                raise ValueError(
                    f"Final result {index} "
                    "is missing reranker_score."
                )

            if chunk_id in seen_chunk_ids:
                raise ValueError(
                    f"Duplicate final chunk_id: "
                    f"{chunk_id}"
                )

            seen_chunk_ids.add(
                chunk_id
            )

    # ==========================================================
    # CLOSE
    # ==========================================================

    def close(self):
        """
        Explicitly release retrieval resources.

        Safe to call more than once.
        """

        if self._closed:
            return

        try:
            if hasattr(
                self,
                "hybrid",
            ):
                self.hybrid.close()

        finally:
            try:
                if hasattr(
                    self,
                    "reranker",
                ):
                    self.reranker.close()

            finally:
                self._closed = True

