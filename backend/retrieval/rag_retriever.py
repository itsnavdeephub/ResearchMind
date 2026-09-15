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
    """

    def __init__(
        self,
        dense_top_k: int = 20,
        bm25_top_k: int = 20,
        rrf_k: int = 60,
        reranker_batch_size: int = 4,
    ):
        """
        Initialize the retrieval pipeline.

        Retrieval is corpus-wide.

        Qdrant:
            Used for dense vector retrieval.

        BM25:
            Used for sparse keyword retrieval.

        No individual embeddings JSON file is selected here.
        The query determines which documents/chunks are retrieved.
        """

        # --------------------------------------------------
        # Hybrid retrieval
        # --------------------------------------------------

        print("\nInitializing hybrid retrieval...")

        self.hybrid = HybridRetriever(
            dense_top_k=dense_top_k,
            bm25_top_k=bm25_top_k,
            rrf_k=rrf_k,
        )

        # --------------------------------------------------
        # BGE reranker
        # --------------------------------------------------

        print("\nInitializing reranker...")

        self.reranker = BGEReranker(
            batch_size=reranker_batch_size
        )

    # ==========================================================
    # SEARCH
    # ==========================================================

    def search(
        self,
        query: str,
        candidate_k: int = 20,
        final_k: int = 5,
    ):
        """
        Execute:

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
        """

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
        )

        print(
            f"\nHybrid candidates: {len(candidates)}"
        )

        if not candidates:
            return []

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

        return results

    # ==========================================================
    # CLOSE
    # ==========================================================

    def close(self):
        """
        Explicitly release retrieval resources.
        """

        if hasattr(self.hybrid, "close"):
            self.hybrid.close()

        if hasattr(self.reranker, "close"):
            self.reranker.close()