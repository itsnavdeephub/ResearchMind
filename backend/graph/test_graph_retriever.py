from backend.graph.graph_retriever import GraphRetriever

DOCUMENT_ID = (
    "528007024733278c19d1cb9b7ccb3b1ed1c54192dbcc661efc3ed3e1e46c958a"
)

def main():
    retriever = GraphRetriever()

    try:
        chunk_id = f"{DOCUMENT_ID}_chunk_0"

        print("\n--- GRAPH RETRIEVER TEST ---")
        print(f"Chunk ID: {chunk_id}")

        result = retriever.retrieve(
            chunk_id=chunk_id,
            neighbor_limit=5
        )

        print("\n--- RETRIEVED GRAPH CONTEXT ---")
        print(result)

        if result:
            print("\nPASS: Graph context retrieved.")
        else:
            print("\nFAIL: No graph context returned.")

    finally:
        retriever.close()


if __name__ == "__main__":
    main()