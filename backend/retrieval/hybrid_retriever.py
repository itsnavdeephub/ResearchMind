from pathlib import Path

from backend.retrieval.embeddings import BGEEmbedder
from backend.database.qdrant_db import QdrantDatabase
from backend.retrieval.bm25 import BM25Retriever


class HybridRetriever:

    def __init__(
        self,
        embeddings_file: str
    ):

        print("Loading BGE-M3...")

        self.embedder = BGEEmbedder()

        print("Connecting to Qdrant...")

        self.qdrant = QdrantDatabase()

        print("Loading BM25...")

        self.bm25 = BM25Retriever(
            embeddings_file
        )

    # ---------------------------------
    # Dense retrieval
    # ---------------------------------

    def dense_search(
        self,
        query: str,
        top_k: int = 10
    ):

        query_vector = (
            self.embedder.encode_query(
                query
            )
        )

        results = self.qdrant.search(
            query_vector=query_vector,
            limit=top_k
        )

        return results

    # ---------------------------------
    # BM25 retrieval
    # ---------------------------------

    def sparse_search(
        self,
        query: str,
        top_k: int = 10
    ):

        return self.bm25.search(
            query=query,
            top_k=top_k
        )

    # ---------------------------------
    # Reciprocal Rank Fusion
    # ---------------------------------

    @staticmethod
    def reciprocal_rank_fusion(
        dense_results,
        sparse_results,
        k: int = 60
    ):

        fused = {}

        # -----------------------------
        # Dense results
        # -----------------------------

        for rank, result in enumerate(
            dense_results,
            start=1
        ):

            payload = result.payload

            chunk_id = payload.get(
                "chunk_id"
            )

            if not chunk_id:
                continue

            if chunk_id not in fused:

                fused[chunk_id] = {

                    "chunk_id":
                        chunk_id,

                    "payload":
                        payload,

                    "dense_rank":
                        rank,

                    "sparse_rank":
                        None,

                    "dense_score":
                        float(
                            result.score
                        ),

                    "sparse_score":
                        0.0,

                    "rrf_score":
                        0.0
                }

            fused[chunk_id][
                "rrf_score"
            ] += 1 / (
                k + rank
            )

        # -----------------------------
        # Sparse / BM25 results
        # -----------------------------

        for rank, result in enumerate(
            sparse_results,
            start=1
        ):

            chunk = result["chunk"]

            chunk_id = chunk.get(
                "chunk_id"
            )

            if not chunk_id:
                continue

            if chunk_id not in fused:

                fused[chunk_id] = {

                    "chunk_id":
                        chunk_id,

                    "payload":
                        chunk,

                    "dense_rank":
                        None,

                    "sparse_rank":
                        rank,

                    "dense_score":
                        0.0,

                    "sparse_score":
                        float(
                            result["score"]
                        ),

                    "rrf_score":
                        0.0
                }

            else:

                fused[chunk_id][
                    "sparse_rank"
                ] = rank

                fused[chunk_id][
                    "sparse_score"
                ] = float(
                    result["score"]
                )

            fused[chunk_id][
                "rrf_score"
            ] += 1 / (
                k + rank
            )

        # -----------------------------
        # Sort by fused score
        # -----------------------------

        ranked = sorted(
            fused.values(),
            key=lambda x: x[
                "rrf_score"
            ],
            reverse=True
        )

        return ranked

    # ---------------------------------
    # Complete hybrid search
    # ---------------------------------

    def search(
        self,
        query: str,
        dense_top_k: int = 10,
        sparse_top_k: int = 10,
        final_top_k: int = 5
    ):

        dense_results = (
            self.dense_search(
                query=query,
                top_k=dense_top_k
            )
        )

        sparse_results = (
            self.sparse_search(
                query=query,
                top_k=sparse_top_k
            )
        )

        fused_results = (
            self.reciprocal_rank_fusion(
                dense_results,
                sparse_results
            )
        )

        return fused_results[
            :final_top_k
        ]