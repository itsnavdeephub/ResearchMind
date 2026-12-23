from backend.retrieval.graph_rag import GraphRAGRetriever


def main():
    retriever = GraphRAGRetriever()

    try:
        query = (
            "multimodal deep learning for early diagnosis "
            "of diabetic retinopathy"
        )

        print("\n--- GRAPH RAG TEST ---")
        print(f"Query: {query}")

        results = retriever.search(
            query=query,
            candidate_k=10,
            final_k=3
        )

        print(f"\nResults returned: {len(results)}")

        for i, result in enumerate(results, start=1):
            print(f"\n--- RESULT {i} ---")
            print("Chunk ID:", result.get("chunk_id"))
            print("Document ID:", result.get("document_id"))
            print("Section:", result.get("section"))
            print("Reranker score:", result.get("reranker_score"))
            print("Text:", result.get("text", "")[:500])
            print("Graph context:", result.get("graph_context"))

        if results:
            print("\nPASS: GraphRAG returned results.")
        else:
            print("\nFAIL: GraphRAG returned no results.")

    finally:
        retriever.close()


if __name__ == "__main__":
    main()