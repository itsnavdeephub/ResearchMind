from backend.retrieval.rag_retriever import (
    ResearchRetriever
)

from backend.graph.graph_retriever import (
    GraphRetriever
)


class GraphRAGRetriever:

    def __init__(
        self,
        embeddings_file: str
    ):

        self.retriever = (
            ResearchRetriever(
                embeddings_file
            )
        )

        self.graph = GraphRetriever()

    def search(
        self,
        query: str,
        candidate_k: int = 20,
        final_k: int = 5
    ):

        # -----------------------------
        # Hybrid + reranker
        # -----------------------------

        ranked_results = (
            self.retriever.search(
                query=query,
                candidate_k=candidate_k,
                final_k=final_k
            )
        )

        # -----------------------------
        # Graph expansion
        # -----------------------------

        final_results = []

        for result in ranked_results:

            chunk_id = result.get(
                "chunk_id"
            )

            if not chunk_id:

                continue

            graph_context = (
                self.graph.retrieve(
                    chunk_id=chunk_id,
                    neighbor_limit=5
                )
            )

            result = dict(result)

            result[
                "graph_context"
            ] = graph_context

            final_results.append(
                result
            )

        return final_results

    def close(self):

        self.retriever.hybrid.qdrant.client.close()

        self.graph.close()