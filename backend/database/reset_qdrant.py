from backend.database.qdrant_db import QdrantDatabase


if __name__ == "__main__":

    print("\n==============================")
    print(" ResearchMind - Qdrant Reset")
    print("==============================\n")

    db = QdrantDatabase()

    collection_name = db.COLLECTION_NAME

    print(
        f"Deleting collection: {collection_name}"
    )

    db.client.delete_collection(
        collection_name=collection_name
    )

    print("Collection deleted.")

    print("Recreating collection...")

    db.client.create_collection(
        collection_name=collection_name,
        vectors_config={
            "size": db.VECTOR_SIZE,
            "distance": "Cosine"
        }
    )

    print("Collection recreated.")

    print(
        "Current vector count:",
        db.count()
    )

    db.client.close()

    print("\nReset complete.")