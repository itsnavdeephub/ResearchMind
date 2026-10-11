from backend.database.neo4j_db import Neo4jDatabase

STALE_ID = "b9740e63-392c-490a-9498-6e9ece9144d4"

db = Neo4jDatabase()

try:
    with db.driver.session(database=db.database) as session:

        result = session.run(
            """
            MATCH (c:Chunk)
            WHERE c.document_id = $stale_id
            DETACH DELETE c
            """,
            stale_id=STALE_ID,
        )

        summary = result.consume()

        print(
            "Stale chunks deleted:",
            summary.counters.nodes_deleted
        )

        result = session.run(
            """
            MATCH (s:Section)
            WHERE s.id STARTS WITH $prefix
            DETACH DELETE s
            """,
            prefix=STALE_ID + ":section:",
        )

        summary = result.consume()

        print(
            "Stale sections deleted:",
            summary.counters.nodes_deleted
        )

finally:
    db.close()
