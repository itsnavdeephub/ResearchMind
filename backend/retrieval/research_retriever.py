from backend.retrieval.graph_rag import GraphRAGRetriever
from backend.retrieval.evidence_builder import EvidenceBuilder


class ResearchEvidenceRetriever:
    """
    High-level retrieval interface for ResearchMind.

    Intended pipeline:

        Research Query
              │
              ▼
        GraphRAGRetriever
              │
              ├── Hybrid Retrieval
              │      ├── BGE-M3
              │      └── BM25
              │
              ├── RRF
              │
              ├── BGE Reranker
              │
              └── Neo4j / Graph context
              │
              ▼
        EvidenceBuilder
              │
              ▼
        Unified research evidence

    This class is intentionally thin. Retrieval logic belongs
    in GraphRAGRetriever and its lower-level components.
    """

    def __init__(
        self,
        embeddings_file=None,
    ):
        """
        Initialize the research evidence retriever.

        embeddings_file is retained as an optional compatibility
        argument for older callers.

        New code should not need to provide it.
        """

        # --------------------------------------------------
        # GraphRAG
        # --------------------------------------------------

        if embeddings_file is None:

            self.graph_rag = (
                GraphRAGRetriever()
            )

        else:

            self.graph_rag = (
                GraphRAGRetriever(
                    embeddings_file
                )
            )

        # --------------------------------------------------
        # Evidence builder
        # --------------------------------------------------

        self.evidence_builder = (
            EvidenceBuilder()
        )

    # ==========================================================
    # RETRIEVE EVIDENCE
    # ==========================================================

    def retrieve(
        self,
        query: str,
        candidate_k: int = 20,
        final_k: int = 5,
    ):
        """
        Retrieve grounded evidence for a research query.

        Parameters
        ----------
        query:
            User's research question.

        candidate_k:
            Number of candidates considered before final
            reranking.

        final_k:
            Number of final evidence chunks returned.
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
        # Hybrid + RRF + reranking + graph
        # --------------------------------------------------

        results = (
            self.graph_rag.search(
                query=query,
                candidate_k=candidate_k,
                final_k=final_k,
            )
        )

        if not results:
            return []

        # --------------------------------------------------
        # Build unified evidence
        # --------------------------------------------------

        evidence = (
            self.evidence_builder.build(
                query=query,
                results=results,
            )
        )

        return evidence

    # ==========================================================
    # CLOSE
    # ==========================================================

    def close(self):
        """
        Explicitly release retrieval resources.
        """

        if hasattr(
            self.graph_rag,
            "close",
        ):
            self.graph_rag.close()