from backend.retrieval.rag_retriever import ResearchRetriever
from backend.graph.graph_retriever import GraphRetriever


class GraphRAGRetriever:
    """
    Graph-augmented research retriever.

    Pipeline:

        Research Query
              │
              ▼
        ResearchRetriever
              │
              ├── BGE-M3 → Qdrant
              ├── BM25
              ├── RRF
              └── BGE Reranker
              │
              ▼
        Ranked evidence
              │
              ▼
        Neo4j graph expansion
              │
              ▼
        Graph-augmented results
    """

    def __init__(self):
        """
        Initialize corpus-wide GraphRAG retrieval.

        No specific paper or embeddings JSON file is supplied.

        The research query determines the relevant chunks.
        """

        # --------------------------------------------------
        # Research retrieval
        # --------------------------------------------------

        print("\nInitializing research retriever...")

        self.retriever = ResearchRetriever()

        # --------------------------------------------------
        # Graph retrieval
        # --------------------------------------------------

        print("\nInitializing graph retriever...")

        self.graph = GraphRetriever()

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
        Retrieve relevant research chunks and enrich them
        using Neo4j graph context.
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
        # Hybrid + RRF + reranking
        # --------------------------------------------------

        ranked_results = self.retriever.search(
            query=query,
            candidate_k=candidate_k,
            final_k=final_k,
        )

        if not ranked_results:
            return []

        # --------------------------------------------------
        # Graph expansion
        # --------------------------------------------------

        final_results = []

        for result in ranked_results:

            if not isinstance(result, dict):
                continue

            chunk_id = result.get("chunk_id")

            if not chunk_id:
                # Never invent a graph identity.
                continue

            # --------------------------------------------------
            # Retrieve graph context using the retrieved chunk
            # --------------------------------------------------

            graph_context = self.graph.retrieve(
                chunk_id=chunk_id,
                neighbor_limit=5,
            )

            enriched_result = dict(result)

            enriched_result["graph_context"] = graph_context

            final_results.append(enriched_result)

        return final_results

    # ==========================================================
    # CLOSE
    # ==========================================================

    def close(self):
        """
        Explicitly release retrieval resources.
        """

        if hasattr(self.retriever, "close"):
            self.retriever.close()

        if hasattr(self.graph, "close"):
            self.graph.close()