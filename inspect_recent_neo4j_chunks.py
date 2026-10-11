from backend.database.neo4j_db import Neo4jDatabase

db = Neo4jDatabase()

query = """
MATCH (c:Chunk)
RETURN
    c.id AS chunk_id,
    c.number AS chunk_number,
    c.text AS text
ORDER BY c.number DESC
LIMIT 50
"""

try:
    with db.driver.session(database=db.database) as session:
        records = list(session.run(query))

        print("CHUNKS RETURNED =", len(records))

        for record in records[:50]:
            print(
                "ID =", record["chunk_id"],
                "| NUMBER =", record["chunk_number"],
                "| TEXT =", str(record["text"])[:100]
            )
finally:
    db.close()
