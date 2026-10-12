from backend.database.neo4j_db import Neo4jDatabase

DOCUMENT_ID = "528007024733278c19d1cb9b7ccb3b1ed1c54192dbcc661efc3ed3e1e46c958a6"

db = Neo4jDatabase()

query = """
MATCH (p:Paper)-[:HAS_CHUNK]->(c:Chunk)
WHERE p.id = $document_id
RETURN
    count(c) AS chunk_count,
    min(c.number) AS first_chunk,
    max(c.number) AS last_chunk
"""

try:
    with db.driver.session(database=db.database) as session:
        record = session.run(
            query,
            document_id=DOCUMENT_ID
        ).single()

        print("RELATIONSHIP CHECK:")
        print(dict(record) if record else "NOT FOUND")
finally:
    db.close()
