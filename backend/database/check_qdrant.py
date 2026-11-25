from backend.database.qdrant_db import QdrantDatabase


if __name__ == "__main__":

    db = QdrantDatabase()

    collection = db.COLLECTION_NAME

    print("\n==============================")
    print(" QDRANT DEEP DIAGNOSTIC")
    print("==============================\n")

    # Collection information
    info = db.client.get_collection(
        collection_name=collection
    )

    print("Collection:")
    print(collection)

    print("\nPoints count from collection info:")
    print(info.points_count)

    print("\nVectors:")
    print(info.config.params.vectors)

    # Exact count
    count_result = db.client.count(
        collection_name=collection,
        exact=True
    )

    print("\nExact count:")
    print(count_result.count)

    # Scroll through points
    points, next_offset = db.client.scroll(
        collection_name=collection,
        limit=100,
        with_payload=True,
        with_vectors=False
    )

    print("\nPoints returned by scroll:")
    print(len(points))

    for i, point in enumerate(points):

        print(f"\n--- POINT {i + 1} ---")

        print("ID:")
        print(point.id)

        print("Document ID:")
        print(
            point.payload.get(
                "document_id"
            )
        )

        print("Chunk ID:")
        print(
            point.payload.get(
                "chunk_id"
            )
        )

        print("Chunk number:")
        print(
            point.payload.get(
                "chunk_number"
            )
        )

        print("Section:")
        print(
            point.payload.get(
                "section"
            )
        )

    try:
        db.close()
    except Exception:
        pass