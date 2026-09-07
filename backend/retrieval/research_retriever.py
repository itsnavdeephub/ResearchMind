from backend.retrieval.graph_rag import (
    GraphRAGRetriever
)

from backend.retrieval.evidence_builder import (
    EvidenceBuilder
)


class ResearchEvidenceRetriever:

    def __init__(
        self,
        embeddings_file: str
    ):

        self.graph_rag = (
            GraphRAGRetriever(
                embeddings_file
            )
        )

        self.evidence_builder = (
            EvidenceBuilder()
        )

    def retrieve(
        self,
        query: str,
        candidate_k: int = 20,
        final_k: int = 5
    ):

        # --------------------------------
        # Hybrid + reranker + graph
        # --------------------------------

        results = (
            self.graph_rag.search(
                query=query,
                candidate_k=candidate_k,
                final_k=final_k
            )
        )

        # --------------------------------
        # Build unified evidence
        # --------------------------------

        evidence = (
            self.evidence_builder.build(
                query=query,
                results=results
            )
        )

        return evidence

    def close(self):

        self.graph_rag.close()