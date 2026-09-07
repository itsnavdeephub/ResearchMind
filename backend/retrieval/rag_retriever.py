from backend.retrieval.hybrid_retriever import (
    HybridRetriever
)

from backend.retrieval.reranker import (
    BGEReranker
)


class ResearchRetriever:

    def __init__(
        self,
        embeddings_file: str
    ):

        print(
            "\nInitializing hybrid retrieval..."
        )

        self.hybrid = HybridRetriever(
            embeddings_file
        )

        print(
            "\nInitializing reranker..."
        )

        self.reranker = BGEReranker()

    def search(
        self,
        query: str,
        candidate_k: int = 20,
        final_k: int = 5
    ):

        # ---------------------------------
        # Dense + BM25 + RRF
        # ---------------------------------

        candidates = (
            self.hybrid.search(
                query=query,
                dense_top_k=candidate_k,
                sparse_top_k=candidate_k,
                final_top_k=candidate_k
            )
        )

        print(
            f"\nHybrid candidates: "
            f"{len(candidates)}"
        )

        # ---------------------------------
        # BGE reranking
        # ---------------------------------

        results = (
            self.reranker.rerank(
                query=query,
                candidates=candidates,
                top_k=final_k
            )
        )

        return results