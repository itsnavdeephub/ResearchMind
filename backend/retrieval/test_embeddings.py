from backend.retrieval.embeddings import BGEEmbedder


if __name__ == "__main__":

    print("Loading BGE-M3...")

    embedder = BGEEmbedder()

    texts = [
        "Quantum machine learning can be used for drug discovery.",
        "Graph-based retrieval improves research literature analysis.",
        "Deep learning models can analyze scientific documents."
    ]

    embeddings = embedder.encode_documents(
        texts
    )

    print("\n========== BGE-M3 TEST ==========")

    print(
        "Number of texts:",
        len(embeddings)
    )

    print(
        "Embedding dimension:",
        len(embeddings[0])
    )

    print(
        "First vector first 10 values:"
    )

    print(
        embeddings[0][:10]
    )