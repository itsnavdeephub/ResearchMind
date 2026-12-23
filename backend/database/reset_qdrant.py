from backend.database.qdrant_db import QdrantDatabase


if __name__ == "__main__":

    print("\n==============================")
    print(" ResearchMind - Qdrant Reset")
    print("==============================\n")

    db = QdrantDatabase()

    try:
        collection_name = db.COLLECTION_NAME

        print(
            f"WARNING: This will permanently delete "
            f"all vectors from collection: {collection_name}"
        )

        confirmation = input(
            "\nType RESET to continue: "
        ).strip()

        if confirmation != "RESET":
            print("\nReset cancelled.")
            raise SystemExit(0)

        print(
            f"\nDeleting collection: {collection_name}"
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
                "distance": "Cosine",
            },
        )

        print("Collection recreated.")

        print(
            "Current vector count:",
            db.count(),
        )

        print("\nReset complete.")

    finally:
        try:
            db.close()
        except Exception:
            pass