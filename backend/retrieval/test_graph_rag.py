from backend.retrieval.graph_rag import GraphRAGRetriever


retriever = GraphRAGRetriever()

query = "What are the major challenges of quantum mechanics in drug design?"

results = retriever.search(
    query=query,
    candidate_k=20,
    final_k=5,
)

print("\n================================")
print("      RESEARCHMIND GRAPH RAG")
print("================================")

print("\nResult count:", len(results))

for i, result in enumerate(results, start=1):

    print(f"\n--- Result {i} ---")

    print(
        "Chunk ID:",
        result.get("chunk_id")
    )

    print(
        "Reranker score:",
        result.get("reranker_score")
    )

    print(
        "RRF score:",
        result.get("rrf_score")
    )

    print(
        "Text:",
        result.get("text", "")[:500]
    )

    print(
        "Graph context:",
        result.get("graph_context")
    )


retriever.close()