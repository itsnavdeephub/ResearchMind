from backend.database.neo4j_db import Neo4jDatabase


DOCUMENT_ID = (
    "528007024733278c19d1cb9b7ccb3b1ed1c54192dbcc661efc3ed3e1e46c958a"
)


def main():
    db = Neo4jDatabase()

    try:
        with db.driver.session(database=db.database) as session:

            print("\n--- RESEARCHMIND GRAPH VERIFICATION ---")
            print(f"Document ID: {DOCUMENT_ID}")

            queries = {
                "Paper": """
                    MATCH (p:Paper {id: $document_id})
                    RETURN count(p) AS count
                """,
                "Chunks": """
                    MATCH (c:Chunk)
                    WHERE c.document_id = $document_id
                    RETURN count(c) AS count
                """,
                "Sections": """
                    MATCH (p:Paper {id: $document_id})
                    -[:HAS_SECTION]->(s:Section)
                    RETURN count(DISTINCT s) AS count
                """,
                "HAS_CHUNK relationships": """
                    MATCH (p:Paper {id: $document_id})
                    -[:HAS_CHUNK]->(c:Chunk)
                    RETURN count(c) AS count
                """,
                "BELONGS_TO relationships": """
                    MATCH (c:Chunk)-[:BELONGS_TO]->(s:Section)
                    WHERE c.document_id = $document_id
                    RETURN count(c) AS count
                """
            }

            for name, query in queries.items():
                result = session.run(
                    query,
                    document_id=DOCUMENT_ID
                )
                record = result.single()
                count = record["count"] if record else 0

                print(f"{name}: {count}")

            print("\n--- SAMPLE RELATIONSHIP ---")

            result = session.run(
                """
                MATCH (p:Paper {id: $document_id})
                      -[:HAS_CHUNK]->
                      (c:Chunk)
                RETURN
                    p.id AS paper_id,
                    c.id AS chunk_id,
                    c.number AS chunk_number
                ORDER BY c.number
                LIMIT 3
                """,
                document_id=DOCUMENT_ID
            )

            records = list(result)

            if records:
                for record in records:
                    print(dict(record))
            else:
                print("No Paper-to-Chunk relationships found.")

    finally:
        db.close()


if __name__ == "__main__":
    main()